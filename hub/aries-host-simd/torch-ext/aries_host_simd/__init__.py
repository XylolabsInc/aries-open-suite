# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
from ctypes import CDLL, c_float, c_int32, c_size_t, c_void_p
from functools import cache
from math import isfinite
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import torch


@cache
def _library():
    rustc = shutil.which("rustc")
    if rustc is None:
        raise RuntimeError("Install rustc 1.100 or later and put it on PATH.")
    extension = ".dylib" if sys.platform == "darwin" else ".so"
    source = Path(__file__).parent / "native/lib.rs"
    with TemporaryDirectory(prefix="xylolabs-simd-") as tmp:
        output = Path(tmp) / f"host_simd{extension}"
        command = [rustc, "--edition=2024", "--crate-type=cdylib", "-C", "opt-level=3",
                   str(source), "-o", str(output)]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(f"Could not build the host SIMD library:\n{result.stderr}")
        return CDLL(str(output))


@cache
def _bind(name, returns, *arguments):
    function = getattr(_library(), name)
    function.argtypes = arguments
    function.restype = returns
    return function


def _tensor(x, dtype=torch.float32):
    if x.device.type != "cpu" or x.layout != torch.strided or x.dtype != dtype or not x.numel():
        raise ValueError(f"expected a nonempty strided CPU tensor with dtype {dtype}")
    return x.detach().resolve_neg().contiguous()


def _same_shape(a, b):
    a, b = _tensor(a), _tensor(b)
    if a.shape != b.shape:
        raise ValueError("inputs must have equal shapes")
    return a, b


def _rows(x):
    x = _tensor(x)
    if x.ndim == 0:
        raise ValueError("expected a tensor with a last dimension")
    width = x.shape[-1]
    return x, x.numel() // width, width


def _vector(x, width):
    x = _tensor(x)
    if x.shape != (width,):
        raise ValueError(f"expected a vector of length {width}")
    return x


def _float(value, name, *, positive=False):
    value = c_float(value).value
    if not isfinite(value) or (positive and value <= 0):
        raise ValueError(f"{name} must be a {'positive ' if positive else ''}finite float32")
    return value


def dot(a: torch.Tensor, b: torch.Tensor) -> float:
    """Dot product over two tensors of the same shape."""
    a, b = _same_shape(a, b)
    return _bind("dot", c_float, c_void_p, c_void_p, c_size_t)(
        a.data_ptr(), b.data_ptr(), a.numel(),
    )


def softmax(x: torch.Tensor) -> torch.Tensor:
    """Apply softmax along the last dimension."""
    x, rows, width = _rows(x)
    out = x.clone()
    _bind("softmax", None, c_void_p, c_size_t, c_size_t)(out.data_ptr(), rows, width)
    return out


__all__ = [
    "dot", "axpy", "rms_norm", "layer_norm", "rope", "swiglu", "geglu",
    "softmax", "fwht", "gqa_decode", "gdn_step",
    "quantize_i8", "dequantize_i8", "pack_f16", "unpack_f16",
]


def axpy(y: torch.Tensor, x: torch.Tensor, alpha: float) -> torch.Tensor:
    """Return y + alpha * x."""
    y, x = _same_shape(y, x)
    out = y.clone()
    alpha = _float(alpha, "alpha")
    _bind("axpy", None, c_void_p, c_void_p, c_size_t, c_float)(out.data_ptr(), x.data_ptr(), x.numel(), alpha)
    return out


def rms_norm(x: torch.Tensor, weight: torch.Tensor, eps: float = 1e-5) -> torch.Tensor:
    """RMS-normalize the last axis and apply its weight vector."""
    x, rows, width = _rows(x)
    weight = _vector(weight, width)
    eps = _float(eps, "eps", positive=True)
    out = torch.empty_like(x)
    _bind("rms_norm", None, c_void_p, c_void_p, c_void_p, c_size_t, c_size_t, c_float)(
        x.data_ptr(), weight.data_ptr(), out.data_ptr(), rows, width, eps,
    )
    return out


def layer_norm(
    x: torch.Tensor, weight: torch.Tensor, bias: torch.Tensor | None = None, eps: float = 1e-5,
) -> torch.Tensor:
    """Layer-normalize the last axis, with an optional bias."""
    x, rows, width = _rows(x)
    weight = _vector(weight, width)
    bias = _vector(bias, width) if bias is not None else None
    eps = _float(eps, "eps", positive=True)
    out = torch.empty_like(x)
    _bind("layer_norm", None, c_void_p, c_void_p, c_void_p, c_void_p, c_size_t, c_size_t, c_float)(
        x.data_ptr(), weight.data_ptr(), bias.data_ptr() if bias is not None else None,
        out.data_ptr(), rows, width, eps,
    )
    return out


def rope(x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
    """Rotate the two halves of each row with the same RoPE tables."""
    x, rows, width = _rows(x)
    if width % 2:
        raise ValueError("RoPE requires an even last dimension")
    cos, sin = _vector(cos, width // 2), _vector(sin, width // 2)
    out = x.clone()
    _bind("rope", None, c_void_p, c_void_p, c_void_p, c_size_t, c_size_t)(
        out.data_ptr(), cos.data_ptr(), sin.data_ptr(), rows, width,
    )
    return out


def _gated(name, gate, up):
    gate, up = _same_shape(gate, up)
    out = torch.empty_like(gate)
    _bind(name, None, c_void_p, c_void_p, c_void_p, c_size_t)(
        gate.data_ptr(), up.data_ptr(), out.data_ptr(), gate.numel(),
    )
    return out


def swiglu(gate: torch.Tensor, up: torch.Tensor) -> torch.Tensor:
    """Multiply a SiLU gate by its companion projection."""
    return _gated("swiglu", gate, up)


def geglu(gate: torch.Tensor, up: torch.Tensor) -> torch.Tensor:
    """Multiply a tanh-GELU gate by its companion projection."""
    return _gated("geglu", gate, up)


def fwht(x: torch.Tensor, block_size: int = 64) -> torch.Tensor:
    """Apply a normalized Walsh–Hadamard transform to each block."""
    x, _, width = _rows(x)
    if (not isinstance(block_size, int) or block_size <= 0 or block_size & (block_size - 1)
            or width % block_size):
        raise ValueError("block_size must be a power of two that divides the last dimension")
    out = x.clone()
    _bind("fwht", None, c_void_p, c_size_t, c_size_t)(out.data_ptr(), out.numel(), block_size)
    return out


def gqa_decode(
    q: torch.Tensor, k: torch.Tensor, v: torch.Tensor, *,
    seq_len: int | None = None, scale: float | None = None, softcap: float | None = None,
) -> torch.Tensor:
    """GQA for one token with a [kv_heads, stride, width] KV cache."""
    q, k, v = _tensor(q), _tensor(k), _tensor(v)
    if q.ndim != 2 or k.ndim != 3 or k.shape != v.shape:
        raise ValueError("expected q [heads, width] and matching k/v [kv_heads, stride, width]")
    q_heads, width = q.shape
    kv_heads, stride, kv_width = k.shape
    if width != kv_width or q_heads % kv_heads:
        raise ValueError("head widths must match and KV heads must divide query heads")
    seq_len = stride if seq_len is None else seq_len
    if not isinstance(seq_len, int) or not 1 <= seq_len <= stride:
        raise ValueError("seq_len must be an integer between 1 and the KV cache stride")
    scale = _float(width ** -0.5 if scale is None else scale, "scale")
    softcap = 0.0 if softcap is None else _float(softcap, "softcap", positive=True)
    out = torch.empty_like(q)
    _bind(
        "gqa_decode", None, c_void_p, c_void_p, c_void_p, c_void_p,
        c_size_t, c_size_t, c_size_t, c_size_t, c_size_t, c_float, c_float,
    )(q.data_ptr(), k.data_ptr(), v.data_ptr(), out.data_ptr(),
      q_heads, kv_heads, stride, seq_len, width, scale, softcap)
    return out


def gdn_step(
    q: torch.Tensor, k: torch.Tensor, v: torch.Tensor, state: torch.Tensor,
    alpha: float, beta: float, eps: float = 1e-6,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Advance one Gated DeltaNet head, returning output and new state."""
    q = _tensor(q)
    if q.ndim != 1:
        raise ValueError("expected a query vector")
    width = q.numel()
    k, v, state = _vector(k, width), _vector(v, width), _tensor(state)
    if state.shape != (width, width):
        raise ValueError("state must have shape [width, width]")
    alpha, beta, eps = _float(alpha, "alpha"), _float(beta, "beta"), _float(eps, "eps", positive=True)
    new_state, out = state.clone(), torch.empty_like(q)
    _bind(
        "gdn_step", None, c_void_p, c_void_p, c_void_p, c_void_p, c_void_p,
        c_size_t, c_float, c_float, c_float,
    )(q.data_ptr(), k.data_ptr(), v.data_ptr(), new_state.data_ptr(), out.data_ptr(), width, alpha, beta, eps)
    return out, new_state


def _affine(name, x, scales, zero_point, in_dtype, out_dtype):
    x = _tensor(x, in_dtype)
    if isinstance(scales, torch.Tensor):
        scales = _tensor(scales)
        if scales.ndim > 1 or (scales.numel() != 1 and (x.ndim == 0 or scales.shape != (x.shape[-1],))):
            raise ValueError("scales must be a scalar or a vector matching the last dimension")
        if not (torch.isfinite(scales) & (scales > 0)).all().item():
            raise ValueError("scales must be positive finite float32 values")
    else:
        scales = torch.tensor([_float(scales, "scale", positive=True)], dtype=torch.float32, device="cpu")
    if not isinstance(zero_point, int) or not -128 <= zero_point <= 127:
        raise ValueError("zero_point must be an integer in [-128, 127]")
    out = torch.empty_like(x, dtype=out_dtype)
    _bind(name, None, c_void_p, c_void_p, c_void_p, c_size_t, c_size_t, c_int32)(
        x.data_ptr(), scales.data_ptr(), out.data_ptr(), x.numel(), scales.numel(), zero_point,
    )
    return out


def quantize_i8(x: torch.Tensor, scales: float | torch.Tensor, zero_point: int = 0) -> torch.Tensor:
    """Round x / scale to even, add zero_point, and clamp to int8."""
    return _affine("quantize_i8", x, scales, zero_point, torch.float32, torch.int8)


def dequantize_i8(x: torch.Tensor, scales: float | torch.Tensor, zero_point: int = 0) -> torch.Tensor:
    """Convert signed codes back to float32 with per-tensor or per-channel scales."""
    return _affine("dequantize_i8", x, scales, zero_point, torch.int8, torch.float32)


def pack_f16(x: torch.Tensor) -> torch.Tensor:
    """Convert float32 to float16 with the runtime's native packer."""
    x = _tensor(x)
    out = torch.empty_like(x, dtype=torch.float16)
    _bind("pack_f16", None, c_void_p, c_void_p, c_size_t)(x.data_ptr(), out.data_ptr(), x.numel())
    return out


def unpack_f16(x: torch.Tensor) -> torch.Tensor:
    """Convert float16 to float32 with the runtime's native unpacker."""
    x = _tensor(x, torch.float16)
    out = torch.empty_like(x, dtype=torch.float32)
    _bind("unpack_f16", None, c_void_p, c_void_p, c_size_t)(x.data_ptr(), out.data_ptr(), x.numel())
    return out
