# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""aries-gemm: Mobilint ARIES (MLA100) INT8/INT4 GEMM compiled to 64-bit ISA .mxq v7/v8
via mxcc, statically checked with mxcc validate, and executed on the host by mxcc sim.
The files are for the simulator; aries-rt does not run them on a card.
"""

import os
import re
import shutil
import subprocess
import tempfile
import weakref
from pathlib import Path
from typing import Optional, Union

import numpy as np
import torch

from ._onnx_emit import emit_gemm_onnx as _emit_gemm_onnx

__all__ = [
    "AriesGemmWeight",
    "emit_gemm_onnx",
    "find_mxcc",
    "linear",
    "prepare_weight",
    "reference",
    "validate",
]

_QUANT_METHODS = ("minmax", "mse", "smoothquant", "gptq")
_ACT_METHODS = ("minmax", "mse", "p99.9", "p99.99")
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
    """Locate the `mxcc` compiler binary via explicit path, MXCC_BIN, PATH, or ~/.local/bin."""
    candidates = [
        mxcc_bin,
        os.environ.get("MXCC_BIN"),
        shutil.which("mxcc"),
        str(Path.home() / ".local" / "bin" / "mxcc"),
    ]
    for c in candidates:
        if c and Path(c).is_file() and os.access(c, os.X_OK):
            return str(Path(c))
    raise FileNotFoundError(
        "aries-gemm: `mxcc` binary not found; install aries-open-suite or set MXCC_BIN"
    )


def emit_gemm_onnx(
    weight: Union[torch.Tensor, np.ndarray],
    bias: Optional[Union[torch.Tensor, np.ndarray]] = None,
    *,
    batch_size: int = 1,
) -> bytes:
    """Emit ONNX opset-17 `Gemm(transB=1)` protobuf bytes using stdlib + numpy only."""
    if batch_size < 1:
        raise ValueError(f"aries-gemm: batch_size must be >= 1, got {batch_size}")
    w = _to_numpy_f32(weight)
    b = _to_numpy_f32(bias) if bias is not None else None
    return _emit_gemm_onnx(w, b, batch_size=batch_size)


class AriesGemmWeight:
    """Compiled Mobilint ARIES `.mxq` v7/v8 GEMM container with its source weight and optional bias."""

    def __init__(
        self,
        mxq_path: Path,
        mxq_bytes: bytes,
        weight: torch.Tensor,
        bias: Optional[torch.Tensor],
        *,
        bits: int,
        quant: str,
        mode: str,
        mxq_version: int,
        owned_dir: Optional[Path] = None,
    ):
        self.mxq_path = Path(mxq_path)
        self.mxq_bytes = mxq_bytes
        self.weight = weight.detach().to(device="cpu", dtype=torch.float32).contiguous()
        self.bias = (
            bias.detach().to(device="cpu", dtype=torch.float32).contiguous()
            if bias is not None
            else None
        )
        self.out_features, self.in_features = tuple(self.weight.shape)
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
        """Remove the temporary build directory if owned by this handle."""
        if self._finalizer is not None and self._finalizer.alive:
            self._finalizer()

    def __enter__(self) -> "AriesGemmWeight":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.cleanup()


def prepare_weight(
    weight: torch.Tensor,
    bias: Optional[torch.Tensor] = None,
    *,
    bits: int = 8,
    quant: str = "mse",
    mode: str = "single",
    mxq_version: int = 7,
    calib: Optional[Union[torch.Tensor, np.ndarray, str, os.PathLike]] = None,
    calib_samples: int = 4,
    act: str = "p99.99",
    bias_correction: bool = True,
    out_path: Optional[Union[str, os.PathLike]] = None,
    mxcc_bin: Optional[Union[str, os.PathLike]] = None,
) -> AriesGemmWeight:
    """Compile `weight` [out, in] and optional `bias` [out] to an ARIES `.mxq` v7/v8 binary via `mxcc compile`."""
    if weight.ndim != 2:
        raise ValueError(f"aries-gemm: weight must be 2D [out, in], got {list(weight.shape)}")
    out_features, in_features = weight.shape
    if bias is not None and tuple(bias.shape) != (out_features,):
        raise ValueError(
            f"aries-gemm: bias shape {list(bias.shape)} does not match out_features={out_features}"
        )
    if bits not in (4, 8):
        raise ValueError(f"aries-gemm: bits must be 4 or 8, got {bits}")
    if quant not in _QUANT_METHODS:
        raise ValueError(f"aries-gemm: quant {quant!r} not in {_QUANT_METHODS}")
    if mode not in _CORE_MODES:
        raise ValueError(f"aries-gemm: mode {mode!r} not in {_CORE_MODES}")
    if mxq_version not in (7, 8):
        raise ValueError(f"aries-gemm: mxq_version must be 7 or 8, got {mxq_version}")
    if act not in _ACT_METHODS:
        raise ValueError(f"aries-gemm: act {act!r} not in {_ACT_METHODS}")

    mxcc = find_mxcc(mxcc_bin)
    onnx_bytes = emit_gemm_onnx(weight, bias, batch_size=1)

    owned_dir: Optional[Path] = None
    if out_path is not None:
        mxq_path = Path(out_path)
        mxq_path.parent.mkdir(parents=True, exist_ok=True)
    else:
        owned_dir = Path(tempfile.mkdtemp(prefix="aries-gemm-"))
        mxq_path = owned_dir / "gemm.mxq"

    with tempfile.TemporaryDirectory(prefix="aries-gemm-build-") as td:
        td_path = Path(td)
        onnx_path = td_path / "gemm.onnx"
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
            "--act",
            act,
            "--mode",
            mode,
            "--mxq-version",
            str(mxq_version),
        ]
        if calib is not None:
            if isinstance(calib, (str, os.PathLike)):
                calib_path = Path(calib)
            else:
                calib_arr = _to_numpy_f32(calib)
                if calib_arr.ndim == 1:
                    calib_arr = calib_arr[None, :]
                if calib_arr.shape[-1] != in_features:
                    raise ValueError(
                        f"aries-gemm: calib last dim {calib_arr.shape[-1]} != in_features={in_features}"
                    )
                calib_path = td_path / "calib.npy"
                np.save(calib_path, calib_arr)
            cmd.extend(["--calib", str(calib_path)])
        else:
            cmd.extend(["--calib-samples", str(calib_samples)])
        if not bias_correction:
            cmd.append("--no-bias-correction")

        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            if owned_dir is not None:
                shutil.rmtree(owned_dir, ignore_errors=True)
            raise RuntimeError(
                f"aries-gemm: `mxcc compile` failed (exit {proc.returncode}):\n{proc.stderr or proc.stdout}"
            )

    return AriesGemmWeight(
        mxq_path=mxq_path,
        mxq_bytes=mxq_path.read_bytes(),
        weight=weight,
        bias=bias,
        bits=bits,
        quant=quant,
        mode=mode,
        mxq_version=mxq_version,
        owned_dir=owned_dir,
    )


def _mxq_path_of(weight_or_path: Union[AriesGemmWeight, str, os.PathLike]) -> Path:
    if isinstance(weight_or_path, AriesGemmWeight):
        return weight_or_path.mxq_path
    return Path(weight_or_path)


def validate(
    weight_or_path: Union[AriesGemmWeight, str, os.PathLike],
    *,
    mxcc_bin: Optional[Union[str, os.PathLike]] = None,
) -> dict:
    """Run `mxcc validate` (container, relocation, and MLA100 ISA rules 1 to 5) on an `.mxq` binary."""
    mxcc = find_mxcc(mxcc_bin)
    mxq_path = _mxq_path_of(weight_or_path)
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
            f"aries-gemm: `mxcc validate` failed (exit {proc.returncode}):\n{out}\n{proc.stderr}"
        )
    return report


def linear(
    x: torch.Tensor,
    weight: AriesGemmWeight,
    *,
    backend: str = "auto",
    mode: str = "auto",
    engine: str = "auto",
    mxcc_bin: Optional[Union[str, os.PathLike]] = None,
) -> torch.Tensor:
    """Compute `y = x @ W^T + b` through the compiled ARIES `.mxq` binary.

    `backend`: `"sim"` runs `mxcc sim` on the host; `"auto"` does the same.
    """
    if x.ndim < 1 or x.shape[-1] != weight.in_features:
        raise ValueError(
            f"aries-gemm: x shape {list(x.shape)} does not match weight in_features={weight.in_features}"
        )
    if backend not in ("auto", "sim"):
        raise ValueError(
            f"aries-gemm: backend must be 'auto' or 'sim', got {backend!r}; for the card, use the package "
            "Xylolabs/onnx-pack-Mobilint-ARIES"
        )
    if engine not in ("auto", "vm", "plan"):
        raise ValueError(f"aries-gemm: engine must be 'auto', 'vm', or 'plan', got {engine!r}")

    lead = tuple(x.shape[:-1])
    rows_np = _to_numpy_f32(x).reshape(-1, weight.in_features)

    sim_mode = mode if mode in _SIM_MODES else "auto"
    mxcc = find_mxcc(mxcc_bin)
    outs = []
    with tempfile.TemporaryDirectory(prefix="aries-gemm-sim-") as td:
        td_path = Path(td)
        for i in range(rows_np.shape[0]):
            in_npy = td_path / f"in_{i}.npy"
            out_npy = td_path / f"out_{i}.npy"
            np.save(in_npy, rows_np[i : i + 1])
            cmd = [
                mxcc,
                "sim",
                str(weight.mxq_path),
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
                    f"aries-gemm: `mxcc sim` failed (exit {proc.returncode}):\n{proc.stderr or proc.stdout}"
                )
            outs.append(np.load(out_npy).reshape(weight.out_features))
    out_np = np.stack(outs, axis=0).astype(np.float32, copy=False)
    return torch.from_numpy(out_np.reshape(*lead, weight.out_features))


def reference(x: torch.Tensor, weight: AriesGemmWeight) -> torch.Tensor:
    """Exact float64 reference: `x @ weight^T + bias`."""
    y = x.to(torch.float64) @ weight.weight.to(dtype=torch.float64, device=x.device).T
    if weight.bias is not None:
        y = y + weight.bias.to(dtype=torch.float64, device=x.device)
    return y
