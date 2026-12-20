# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""aries-fused-mlp: Mobilint ARIES (MLA100) fused 2-layer MLP (`Gemm -> Relu -> Gemm`),
`Conv+BN+Act`, and `SwiGLU` compiler and runner using `mxcc` and `aries-rt`.
"""

import ctypes
import json
import os
import re
import shutil
import subprocess
import tempfile
import weakref
from pathlib import Path
from typing import Any, Dict, Optional, Tuple, Union

import numpy as np
import torch
import torch.nn.functional as F

from ._onnx_emit import (
    emit_conv_bn_act_onnx as _emit_conv_bn_act_onnx,
    emit_mlp_onnx as _emit_mlp_onnx,
    emit_swiglu_onnx as _emit_swiglu_onnx,
)

__all__ = [
    "AriesFusedMlp",
    "emit_conv_bn_act_onnx",
    "emit_mlp_onnx",
    "emit_swiglu_onnx",
    "find_aries_rt",
    "find_mxcc",
    "mlp",
    "prepare_conv_bn_act",
    "prepare_mlp",
    "prepare_swiglu",
    "reference",
    "run_device",
    "validate",
]

_QUANT_METHODS = ("minmax", "mse", "smoothquant", "gptq")
_CORE_MODES = ("single", "multi", "global4", "global8", "all")
_SIM_MODES = ("auto", "single", "global4", "global8")
_VALIDATE_RE = re.compile(
    r"^(PASS|FAIL)\s+.+?\(MXQv(\d+),\s*streams=(\d+),\s*words=(\d+),\s*relocs=(\d+),\s*errors=(\d+),\s*warnings=(\d+)\)",
    re.M,
)


def _to_numpy_f32(t: Union[torch.Tensor, np.ndarray]) -> np.ndarray:
    if isinstance(t, torch.Tensor):
        return np.ascontiguousarray(t.detach().to(device="cpu", dtype=torch.float32).numpy())
    return np.ascontiguousarray(np.asarray(t, dtype=np.float32))


def find_mxcc(mxcc_bin: Optional[Union[str, os.PathLike]] = None) -> str:
    """Locate `mxcc` via explicit path, MXCC_BIN, PATH, or ~/.local/bin."""
    for c in (
        mxcc_bin,
        os.environ.get("MXCC_BIN"),
        shutil.which("mxcc"),
        str(Path.home() / ".local" / "bin" / "mxcc"),
    ):
        if c and Path(c).is_file() and os.access(c, os.X_OK):
            return str(Path(c))
    raise FileNotFoundError(
        "aries-fused-mlp: `mxcc` binary not found; install aries-open-suite or set MXCC_BIN"
    )


def find_aries_rt(aries_rt_bin: Optional[Union[str, os.PathLike]] = None) -> str:
    """Locate `aries-rt` via explicit path, ARIES_RT_BIN, PATH, or ~/.local/bin."""
    for c in (
        aries_rt_bin,
        os.environ.get("ARIES_RT_BIN"),
        shutil.which("aries-rt"),
        str(Path.home() / ".local" / "bin" / "aries-rt"),
    ):
        if c and Path(c).is_file() and os.access(c, os.X_OK):
            return str(Path(c))
    raise FileNotFoundError(
        "aries-fused-mlp: `aries-rt` binary not found; install aries-open-suite or set ARIES_RT_BIN"
    )


def _find_aries_rt_lib(aries_rt_bin: Optional[Union[str, os.PathLike]] = None) -> Optional[str]:
    candidates = [os.environ.get("ARIES_RT_LIB")]
    if aries_rt_bin:
        candidates.append(str(Path(aries_rt_bin).parent / "libaries_open_rt.so"))
    for base in (Path.home() / ".local" / "lib", Path("/usr/local/lib")):
        candidates.append(str(base / "libaries_open_rt.so"))
    for c in candidates:
        if c and Path(c).is_file():
            return str(Path(c))
    return None


def emit_mlp_onnx(
    w1: Union[torch.Tensor, np.ndarray],
    w2: Union[torch.Tensor, np.ndarray],
    b1: Optional[Union[torch.Tensor, np.ndarray]] = None,
    b2: Optional[Union[torch.Tensor, np.ndarray]] = None,
    *,
    activation: str = "relu",
    batch_size: int = 1,
) -> bytes:
    """Emit a 2-layer MLP (`Gemm -> Act -> Gemm`) ONNX protobuf using stdlib + numpy only."""
    return _emit_mlp_onnx(
        _to_numpy_f32(w1),
        _to_numpy_f32(w2),
        _to_numpy_f32(b1) if b1 is not None else None,
        _to_numpy_f32(b2) if b2 is not None else None,
        activation=activation,
        batch_size=batch_size,
    )


def emit_swiglu_onnx(
    w_gate: Union[torch.Tensor, np.ndarray],
    w_up: Union[torch.Tensor, np.ndarray],
    w_down: Union[torch.Tensor, np.ndarray],
    *,
    seq_len: int = 1,
) -> bytes:
    """Emit a SwiGLU block ONNX protobuf matching `mxcc-ir` SSA fusion."""
    return _emit_swiglu_onnx(
        _to_numpy_f32(w_gate),
        _to_numpy_f32(w_up),
        _to_numpy_f32(w_down),
        seq_len=seq_len,
    )


def emit_conv_bn_act_onnx(
    weight: Union[torch.Tensor, np.ndarray],
    bias: Optional[Union[torch.Tensor, np.ndarray]] = None,
    *,
    bn_scale: Optional[Union[torch.Tensor, np.ndarray]] = None,
    bn_bias: Optional[Union[torch.Tensor, np.ndarray]] = None,
    bn_mean: Optional[Union[torch.Tensor, np.ndarray]] = None,
    bn_var: Optional[Union[torch.Tensor, np.ndarray]] = None,
    eps: float = 1e-5,
    activation: str = "relu",
    input_hw: Tuple[int, int] = (8, 8),
    strides: Tuple[int, int] = (1, 1),
    pads: Tuple[int, int, int, int] = (1, 1, 1, 1),
) -> bytes:
    """Emit a `Conv -> BatchNormalization -> Act` ONNX protobuf."""
    data, _ = _emit_conv_bn_act_onnx(
        _to_numpy_f32(weight),
        _to_numpy_f32(bias) if bias is not None else None,
        bn_scale=_to_numpy_f32(bn_scale) if bn_scale is not None else None,
        bn_bias=_to_numpy_f32(bn_bias) if bn_bias is not None else None,
        bn_mean=_to_numpy_f32(bn_mean) if bn_mean is not None else None,
        bn_var=_to_numpy_f32(bn_var) if bn_var is not None else None,
        eps=eps,
        activation=activation,
        input_hw=input_hw,
        strides=strides,
        pads=pads,
    )
    return data


class AriesFusedMlp:
    """Compiled Mobilint ARIES `.mxq` fused MLP, SwiGLU, or Conv+BN+Act block."""

    def __init__(
        self,
        mxq_path: Path,
        mxq_bytes: bytes,
        kind: str,
        input_shape: Tuple[int, ...],
        output_shape: Tuple[int, ...],
        params: Dict[str, Any],
        *,
        bits: int,
        quant: str,
        mode: str,
        mxq_version: int,
        owned_dir: Optional[Path] = None,
    ):
        self.mxq_path = Path(mxq_path)
        self.mxq_bytes = mxq_bytes
        self.kind = kind
        self.input_shape = tuple(input_shape)
        self.output_shape = tuple(output_shape)
        self.params = params
        self.bits = bits
        self.quant = quant
        self.mode = mode
        self.mxq_version = mxq_version
        self._owned_dir = owned_dir
        self._finalizer = (
            weakref.finalize(self, shutil.rmtree, str(owned_dir), True)
            if owned_dir is not None
            else None
        )

    def cleanup(self) -> None:
        """Remove temporary build directory if owned by this handle."""
        if self._finalizer is not None and self._finalizer.alive:
            self._finalizer()

    def __enter__(self) -> "AriesFusedMlp":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.cleanup()


def _compile_onnx(
    onnx_bytes: bytes,
    *,
    bits: int,
    quant: str,
    mode: str,
    mxq_version: int,
    calib: Optional[Union[torch.Tensor, np.ndarray, str, os.PathLike]],
    calib_samples: int,
    out_path: Optional[Union[str, os.PathLike]],
    mxcc_bin: Optional[Union[str, os.PathLike]],
) -> Tuple[Path, Optional[Path]]:
    if bits not in (4, 8):
        raise ValueError(f"aries-fused-mlp: bits must be 4 or 8, got {bits}")
    if quant not in _QUANT_METHODS:
        raise ValueError(f"aries-fused-mlp: quant {quant!r} not in {_QUANT_METHODS}")
    if mode not in _CORE_MODES:
        raise ValueError(f"aries-fused-mlp: mode {mode!r} not in {_CORE_MODES}")
    if mxq_version not in (7, 8):
        raise ValueError(f"aries-fused-mlp: mxq_version must be 7 or 8, got {mxq_version}")

    mxcc = find_mxcc(mxcc_bin)
    owned_dir: Optional[Path] = None
    if out_path is not None:
        mxq_path = Path(out_path)
        mxq_path.parent.mkdir(parents=True, exist_ok=True)
    else:
        owned_dir = Path(tempfile.mkdtemp(prefix="aries-fused-mlp-"))
        mxq_path = owned_dir / "block.mxq"

    with tempfile.TemporaryDirectory(prefix="aries-fused-mlp-build-") as td:
        td_path = Path(td)
        onnx_path = td_path / "block.onnx"
        onnx_path.write_bytes(onnx_bytes)
        cmd = [
            mxcc,
            "compile",
            str(onnx_path),
            "-o",
            str(mxq_path),
            "--bits",
            str(bits),
            "--weights",
            quant,
            "--mode",
            mode,
            "--mxq-version",
            str(mxq_version),
        ]
        if calib is not None:
            if isinstance(calib, (str, os.PathLike)):
                calib_path = Path(calib)
            else:
                calib_path = td_path / "calib.npy"
                np.save(calib_path, _to_numpy_f32(calib))
            cmd.extend(["--calib", str(calib_path)])
        else:
            cmd.extend(["--calib-samples", str(calib_samples)])
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            if owned_dir is not None:
                shutil.rmtree(owned_dir, ignore_errors=True)
            raise RuntimeError(
                f"aries-fused-mlp: `mxcc compile` failed (exit {proc.returncode}):\n{proc.stderr or proc.stdout}"
            )
    return mxq_path, owned_dir


def prepare_mlp(
    w1: torch.Tensor,
    w2: torch.Tensor,
    b1: Optional[torch.Tensor] = None,
    b2: Optional[torch.Tensor] = None,
    *,
    activation: str = "relu",
    bits: int = 8,
    quant: str = "mse",
    mode: str = "single",
    mxq_version: int = 7,
    calib: Optional[Union[torch.Tensor, np.ndarray, str, os.PathLike]] = None,
    calib_samples: int = 4,
    out_path: Optional[Union[str, os.PathLike]] = None,
    mxcc_bin: Optional[Union[str, os.PathLike]] = None,
) -> AriesFusedMlp:
    """Compile a fused 2-layer MLP (`Gemm -> Act -> Gemm`) into an ARIES `.mxq` binary."""
    if w1.ndim != 2 or w2.ndim != 2:
        raise ValueError("aries-fused-mlp: w1 and w2 must be 2D [out, in]")
    hidden, in_features = w1.shape
    out_features, h2 = w2.shape
    if h2 != hidden:
        raise ValueError(f"aries-fused-mlp: w1 hidden {hidden} != w2 in_features {h2}")

    onnx_bytes = emit_mlp_onnx(w1, w2, b1, b2, activation=activation, batch_size=1)
    mxq_path, owned_dir = _compile_onnx(
        onnx_bytes,
        bits=bits,
        quant=quant,
        mode=mode,
        mxq_version=mxq_version,
        calib=calib,
        calib_samples=calib_samples,
        out_path=out_path,
        mxcc_bin=mxcc_bin,
    )
    params = {
        "w1": w1.detach().to("cpu", torch.float32).contiguous(),
        "w2": w2.detach().to("cpu", torch.float32).contiguous(),
        "b1": b1.detach().to("cpu", torch.float32).contiguous() if b1 is not None else None,
        "b2": b2.detach().to("cpu", torch.float32).contiguous() if b2 is not None else None,
        "activation": activation,
    }
    return AriesFusedMlp(
        mxq_path=mxq_path,
        mxq_bytes=mxq_path.read_bytes(),
        kind="mlp",
        input_shape=(1, in_features),
        output_shape=(1, out_features),
        params=params,
        bits=bits,
        quant=quant,
        mode=mode,
        mxq_version=mxq_version,
        owned_dir=owned_dir,
    )


def prepare_swiglu(
    w_gate: torch.Tensor,
    w_up: torch.Tensor,
    w_down: torch.Tensor,
    *,
    seq_len: int = 1,
    bits: int = 8,
    quant: str = "mse",
    mode: str = "single",
    mxq_version: int = 7,
    calib: Optional[Union[torch.Tensor, np.ndarray, str, os.PathLike]] = None,
    calib_samples: int = 4,
    out_path: Optional[Union[str, os.PathLike]] = None,
    mxcc_bin: Optional[Union[str, os.PathLike]] = None,
) -> AriesFusedMlp:
    """Compile a fused SwiGLU FFN (`silu(x Wg^T) * (x Wu^T) @ Wd^T`) into an ARIES `.mxq` binary."""
    if w_gate.ndim != 2 or w_up.ndim != 2 or w_down.ndim != 2:
        raise ValueError("aries-fused-mlp: w_gate, w_up, and w_down must be 2D [out, in]")
    ffn, hidden = w_gate.shape
    out_dim, wd_in = w_down.shape
    if tuple(w_up.shape) != (ffn, hidden) or wd_in != ffn:
        raise ValueError("aries-fused-mlp: inconsistent SwiGLU weight shapes")

    onnx_bytes = emit_swiglu_onnx(w_gate, w_up, w_down, seq_len=seq_len)
    mxq_path, owned_dir = _compile_onnx(
        onnx_bytes,
        bits=bits,
        quant=quant,
        mode=mode,
        mxq_version=mxq_version,
        calib=calib,
        calib_samples=calib_samples,
        out_path=out_path,
        mxcc_bin=mxcc_bin,
    )
    params = {
        "w_gate": w_gate.detach().to("cpu", torch.float32).contiguous(),
        "w_up": w_up.detach().to("cpu", torch.float32).contiguous(),
        "w_down": w_down.detach().to("cpu", torch.float32).contiguous(),
    }
    return AriesFusedMlp(
        mxq_path=mxq_path,
        mxq_bytes=mxq_path.read_bytes(),
        kind="swiglu",
        input_shape=(1, seq_len, hidden),
        output_shape=(1, seq_len, out_dim),
        params=params,
        bits=bits,
        quant=quant,
        mode=mode,
        mxq_version=mxq_version,
        owned_dir=owned_dir,
    )


def prepare_conv_bn_act(
    weight: torch.Tensor,
    bias: Optional[torch.Tensor] = None,
    *,
    bn_scale: Optional[torch.Tensor] = None,
    bn_bias: Optional[torch.Tensor] = None,
    bn_mean: Optional[torch.Tensor] = None,
    bn_var: Optional[torch.Tensor] = None,
    eps: float = 1e-5,
    activation: str = "relu",
    input_hw: Tuple[int, int] = (8, 8),
    strides: Tuple[int, int] = (1, 1),
    pads: Tuple[int, int, int, int] = (1, 1, 1, 1),
    bits: int = 8,
    quant: str = "mse",
    mode: str = "single",
    mxq_version: int = 7,
    calib: Optional[Union[torch.Tensor, np.ndarray, str, os.PathLike]] = None,
    calib_samples: int = 4,
    out_path: Optional[Union[str, os.PathLike]] = None,
    mxcc_bin: Optional[Union[str, os.PathLike]] = None,
) -> AriesFusedMlp:
    """Compile a fused `Conv -> BatchNormalization -> Act` block into an ARIES `.mxq` binary."""
    if weight.ndim != 4:
        raise ValueError(f"aries-fused-mlp: conv weight must be 4D [OC, IC, KH, KW], got {list(weight.shape)}")
    oc, ic, _, _ = weight.shape
    onnx_bytes, out_shape = _emit_conv_bn_act_onnx(
        _to_numpy_f32(weight),
        _to_numpy_f32(bias) if bias is not None else None,
        bn_scale=_to_numpy_f32(bn_scale) if bn_scale is not None else None,
        bn_bias=_to_numpy_f32(bn_bias) if bn_bias is not None else None,
        bn_mean=_to_numpy_f32(bn_mean) if bn_mean is not None else None,
        bn_var=_to_numpy_f32(bn_var) if bn_var is not None else None,
        eps=eps,
        activation=activation,
        input_hw=input_hw,
        strides=strides,
        pads=pads,
    )
    mxq_path, owned_dir = _compile_onnx(
        onnx_bytes,
        bits=bits,
        quant=quant,
        mode=mode,
        mxq_version=mxq_version,
        calib=calib,
        calib_samples=calib_samples,
        out_path=out_path,
        mxcc_bin=mxcc_bin,
    )
    params = {
        "weight": weight.detach().to("cpu", torch.float32).contiguous(),
        "bias": bias.detach().to("cpu", torch.float32).contiguous() if bias is not None else None,
        "bn_scale": bn_scale.detach().to("cpu", torch.float32).contiguous() if bn_scale is not None else None,
        "bn_bias": bn_bias.detach().to("cpu", torch.float32).contiguous() if bn_bias is not None else None,
        "bn_mean": bn_mean.detach().to("cpu", torch.float32).contiguous() if bn_mean is not None else None,
        "bn_var": bn_var.detach().to("cpu", torch.float32).contiguous() if bn_var is not None else None,
        "eps": eps,
        "activation": activation,
        "strides": strides,
        "pads": pads,
    }
    return AriesFusedMlp(
        mxq_path=mxq_path,
        mxq_bytes=mxq_path.read_bytes(),
        kind="conv_bn_act",
        input_shape=(1, ic, input_hw[0], input_hw[1]),
        output_shape=out_shape,
        params=params,
        bits=bits,
        quant=quant,
        mode=mode,
        mxq_version=mxq_version,
        owned_dir=owned_dir,
    )


def _mxq_path_of(module_or_path: Union[AriesFusedMlp, str, os.PathLike]) -> Path:
    if isinstance(module_or_path, AriesFusedMlp):
        return module_or_path.mxq_path
    return Path(module_or_path)


def validate(
    module_or_path: Union[AriesFusedMlp, str, os.PathLike],
    *,
    mxcc_bin: Optional[Union[str, os.PathLike]] = None,
) -> dict:
    """Run `mxcc validate` static container, relocation, and MLA100 ISA rules 1 to 5."""
    mxcc = find_mxcc(mxcc_bin)
    mxq_path = _mxq_path_of(module_or_path)
    proc = subprocess.run([mxcc, "validate", str(mxq_path)], capture_output=True, text=True)
    out = proc.stdout.strip()
    m = _VALIDATE_RE.search(out)
    report = {
        "passed": proc.returncode == 0 and (m is not None and m.group(1) == "PASS"),
        "mxq_path": str(mxq_path),
        "format_version": int(m.group(2)) if m else None,
        "streams": int(m.group(3)) if m else None,
        "words": int(m.group(4)) if m else None,
        "relocs": int(m.group(5)) if m else None,
        "errors": int(m.group(6)) if m else None,
        "warnings": int(m.group(7)) if m else None,
        "stdout": out,
    }
    if proc.returncode != 0:
        raise RuntimeError(
            f"aries-fused-mlp: `mxcc validate` failed (exit {proc.returncode}):\n{out}\n{proc.stderr}"
        )
    return report


def run_device(
    module_or_path: Union[AriesFusedMlp, str, os.PathLike],
    x: Optional[Union[torch.Tensor, np.ndarray]] = None,
    *,
    device: str = "/dev/aries0",
    mock: bool = False,
    mode: Optional[str] = None,
    iters: int = 1,
    aries_rt_bin: Optional[Union[str, os.PathLike]] = None,
) -> dict:
    """Execute `.mxq` via `aries-rt run --json` on `/dev/aries0` or `--mock`."""
    rt = find_aries_rt(aries_rt_bin)
    mxq_path = _mxq_path_of(module_or_path)
    with tempfile.TemporaryDirectory(prefix="aries-fused-mlp-rt-") as td:
        cmd = [rt, "run", str(mxq_path), "--iters", str(max(1, int(iters))), "--json"]
        if mock:
            cmd.append("--mock")
        else:
            cmd.extend(["--device", device])
        if mode is not None:
            cmd.extend(["--mode", mode])
        if x is not None:
            in_npy = Path(td) / "in.npy"
            np.save(in_npy, _to_numpy_f32(x))
            cmd.extend(["--input", str(in_npy)])
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(
                f"aries-fused-mlp: `aries-rt run` failed (exit {proc.returncode}):\n{proc.stderr or proc.stdout}"
            )
        return json.loads(proc.stdout)


def _infer_via_ffi(
    lib_path: str,
    mxq_path: Path,
    x_np: np.ndarray,
    *,
    device: str,
    mock: bool,
    mode: str,
    out_shape: Tuple[int, ...],
) -> np.ndarray:
    lib = ctypes.CDLL(lib_path)
    lib.aries_open_rt_open.argtypes = [ctypes.c_char_p, ctypes.c_int]
    lib.aries_open_rt_open.restype = ctypes.c_void_p
    lib.aries_open_rt_close.argtypes = [ctypes.c_void_p]
    lib.aries_open_rt_load_model.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
    lib.aries_open_rt_load_model.restype = ctypes.c_void_p
    lib.aries_open_rt_unload_model.argtypes = [ctypes.c_void_p]
    lib.aries_open_rt_infer_f32.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_float),
        ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_float),
        ctypes.c_size_t,
    ]
    lib.aries_open_rt_infer_f32.restype = ctypes.c_int

    mode_code = {"auto": 0, "single": 1, "multi": 2, "global4": 3, "global8": 4}.get(mode, 0)
    rt = lib.aries_open_rt_open(device.encode("utf-8"), 1 if mock else 0)
    if not rt:
        raise RuntimeError(f"aries-fused-mlp: failed to open ARIES runtime ({device}, mock={mock})")
    model = None
    try:
        model = lib.aries_open_rt_load_model(rt, str(mxq_path).encode("utf-8"), mode_code)
        if not model:
            raise RuntimeError(f"aries-fused-mlp: failed to load {mxq_path} via libaries_open_rt")
        n_out = int(np.prod(out_shape))
        in_buf = np.ascontiguousarray(x_np, dtype=np.float32).reshape(-1)
        out_buf = np.empty((n_out,), dtype=np.float32)
        rc = lib.aries_open_rt_infer_f32(
            model,
            in_buf.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            in_buf.size,
            out_buf.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            out_buf.size,
        )
        if rc < 0:
            raise RuntimeError(f"aries-fused-mlp: aries_open_rt_infer_f32 failed with code {rc}")
        return out_buf.reshape(out_shape)
    finally:
        if model:
            lib.aries_open_rt_unload_model(model)
        lib.aries_open_rt_close(rt)


def mlp(
    x: torch.Tensor,
    module: AriesFusedMlp,
    *,
    backend: str = "auto",
    device: str = "/dev/aries0",
    mode: str = "auto",
    engine: str = "auto",
    mock: bool = False,
    mxcc_bin: Optional[Union[str, os.PathLike]] = None,
    aries_rt_bin: Optional[Union[str, os.PathLike]] = None,
) -> torch.Tensor:
    """Execute a compiled `AriesFusedMlp` block via `mxcc sim` or `libaries_open_rt`."""
    if backend not in ("auto", "sim", "device"):
        raise ValueError(f"aries-fused-mlp: backend must be 'auto', 'sim', or 'device', got {backend!r}")
    if engine not in ("auto", "vm", "plan"):
        raise ValueError(f"aries-fused-mlp: engine must be 'auto', 'vm', or 'plan', got {engine!r}")

    lib_path = _find_aries_rt_lib(aries_rt_bin)
    chosen = backend
    if chosen == "auto":
        chosen = "device" if (lib_path is not None and (mock or Path(device).exists())) else "sim"

    if module.kind == "mlp":
        if x.ndim < 1 or x.shape[-1] != module.input_shape[-1]:
            raise ValueError(
                f"aries-fused-mlp: x shape {list(x.shape)} does not match input dim {module.input_shape[-1]}"
            )
        lead = tuple(x.shape[:-1])
        items = [_to_numpy_f32(x).reshape(-1, module.input_shape[-1])[i : i + 1] for i in range(int(np.prod(lead or (1,))))]
        final_shape = (*lead, module.output_shape[-1])
    else:
        x_np = _to_numpy_f32(x)
        if tuple(x_np.shape) != module.input_shape:
            raise ValueError(
                f"aries-fused-mlp: expected x shape {module.input_shape}, got {tuple(x_np.shape)}"
            )
        items = [x_np]
        final_shape = module.output_shape

    if chosen == "device":
        if lib_path is None:
            raise RuntimeError(
                "aries-fused-mlp: backend='device' requires libaries_open_rt.so (set ARIES_RT_LIB); "
                "use backend='sim' or run_device()"
            )
        outs = [
            _infer_via_ffi(
                lib_path,
                module.mxq_path,
                item,
                device=device,
                mock=mock,
                mode=mode,
                out_shape=module.output_shape,
            )
            for item in items
        ]
        arr = np.concatenate(outs, axis=0) if len(outs) > 1 else outs[0]
        return torch.from_numpy(arr.reshape(final_shape).astype(np.float32, copy=False))

    sim_mode = mode if mode in _SIM_MODES else "auto"
    mxcc = find_mxcc(mxcc_bin)
    outs = []
    with tempfile.TemporaryDirectory(prefix="aries-fused-mlp-sim-") as td:
        td_path = Path(td)
        for i, item in enumerate(items):
            in_npy = td_path / f"in_{i}.npy"
            out_npy = td_path / f"out_{i}.npy"
            np.save(in_npy, item)
            cmd = [
                mxcc,
                "sim",
                str(module.mxq_path),
                "--inputs",
                str(in_npy),
                "-o",
                str(out_npy),
                "--mode",
                sim_mode,
                "--engine",
                engine,
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                raise RuntimeError(
                    f"aries-fused-mlp: `mxcc sim` failed (exit {proc.returncode}):\n{proc.stderr or proc.stdout}"
                )
            outs.append(np.load(out_npy))
    arr = np.concatenate(outs, axis=0) if len(outs) > 1 else outs[0]
    return torch.from_numpy(arr.reshape(final_shape).astype(np.float32, copy=False))


def reference(x: torch.Tensor, module: AriesFusedMlp) -> torch.Tensor:
    """Exact float64 reference for `mlp`, `swiglu`, or `conv_bn_act`."""
    xd = x.to(torch.float64)
    p = module.params
    if module.kind == "mlp":
        h = xd @ p["w1"].to(dtype=torch.float64, device=xd.device).T
        if p["b1"] is not None:
            h = h + p["b1"].to(dtype=torch.float64, device=xd.device)
        h = F.silu(h) if p["activation"] == "silu" else F.relu(h)
        y = h @ p["w2"].to(dtype=torch.float64, device=xd.device).T
        if p["b2"] is not None:
            y = y + p["b2"].to(dtype=torch.float64, device=xd.device)
        return y
    if module.kind == "swiglu":
        g = xd @ p["w_gate"].to(dtype=torch.float64, device=xd.device).T
        u = xd @ p["w_up"].to(dtype=torch.float64, device=xd.device).T
        return (F.silu(g) * u) @ p["w_down"].to(dtype=torch.float64, device=xd.device).T
    if module.kind == "conv_bn_act":
        pt, pl, pb, pr = p["pads"]
        if (pt, pl) == (pb, pr):
            y = F.conv2d(
                xd,
                p["weight"].to(dtype=torch.float64, device=xd.device),
                p["bias"].to(dtype=torch.float64, device=xd.device) if p["bias"] is not None else None,
                stride=p["strides"],
                padding=(pt, pl),
            )
        else:
            xpad = F.pad(xd, (pl, pr, pt, pb))
            y = F.conv2d(
                xpad,
                p["weight"].to(dtype=torch.float64, device=xd.device),
                p["bias"].to(dtype=torch.float64, device=xd.device) if p["bias"] is not None else None,
                stride=p["strides"],
                padding=0,
            )
        if any(p[k] is not None for k in ("bn_scale", "bn_bias", "bn_mean", "bn_var")):
            oc = p["weight"].shape[0]
            s = p["bn_scale"].to(dtype=torch.float64, device=xd.device) if p["bn_scale"] is not None else torch.ones(oc, dtype=torch.float64, device=xd.device)
            b = p["bn_bias"].to(dtype=torch.float64, device=xd.device) if p["bn_bias"] is not None else torch.zeros(oc, dtype=torch.float64, device=xd.device)
            m = p["bn_mean"].to(dtype=torch.float64, device=xd.device) if p["bn_mean"] is not None else torch.zeros(oc, dtype=torch.float64, device=xd.device)
            v = p["bn_var"].to(dtype=torch.float64, device=xd.device) if p["bn_var"] is not None else torch.ones(oc, dtype=torch.float64, device=xd.device)
            y = F.batch_norm(y, m, v, s, b, training=False, eps=p["eps"])
        if p["activation"] == "relu":
            y = F.relu(y)
        elif p["activation"] == "silu":
            y = F.silu(y)
        return y
    raise ValueError(f"aries-fused-mlp: unknown module kind {module.kind!r}")
