# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""aries-hadamard-quant: standalone pure-PyTorch block Hadamard rotation (M=64/128) and
symmetric A8/A16/W4/O8/O16 quantization matching Mobilint ARIES (MLA100) aries-ext.
"""

from typing import Optional, Tuple, Union

import torch

__all__ = [
    "ARIES_A16_MAX",
    "ARIES_A16_MIN",
    "ARIES_ACC_I30_GUARD_MAX",
    "dequant_o16",
    "dequant_o8",
    "dequant_w4",
    "fwht_block",
    "hadamard_block_for_dim",
    "hadamard_linear",
    "ifwht_block",
    "quantize_a16",
    "quantize_a8",
    "quantize_w4",
    "reference",
]

ARIES_A16_MIN = -32_768
ARIES_A16_MAX = 32_639
ARIES_ACC_I30_GUARD_MAX = 500_000_000.0


def _round_half_away(x: torch.Tensor) -> torch.Tensor:
    """Round half away from zero, matching Rust f32::round() and aries-ext host_simd."""
    ax = x.abs()
    tr = torch.trunc(ax)
    r = torch.where((ax - tr) >= 0.5, tr + 1.0, tr)
    return torch.copysign(r, x)


def hadamard_block_for_dim(dim: int, max_block: int = 64) -> int:
    """Largest power-of-two Hadamard block <= max_block that divides dim."""
    if dim < 2 or max_block < 2:
        return 1
    lowbit = dim & -dim
    max_pow = min(lowbit, 1 << 30)
    cap = 1 << (max_block.bit_length() - 1)
    return max(1, min(max_pow, cap))


def _resolve_block(dim: int, block_size: int, cap_to_dim: bool) -> int:
    if block_size < 1:
        raise ValueError(f"aries-hadamard-quant: block_size must be >= 1, got {block_size}")
    if cap_to_dim:
        return hadamard_block_for_dim(dim, block_size)
    if (block_size & (block_size - 1)) != 0:
        raise ValueError(f"aries-hadamard-quant: block_size must be a power of two, got {block_size}")
    if dim % block_size != 0:
        raise ValueError(
            f"aries-hadamard-quant: last dimension {dim} is not divisible by block_size={block_size}"
        )
    return block_size


def fwht_block(
    x: torch.Tensor,
    block_size: int = 64,
    *,
    normalize: bool = True,
    cap_to_dim: bool = False,
) -> torch.Tensor:
    """Block fast Hadamard transform along the last dimension matching aries-ext fwht_blocks_inplace.

    Computes butterfly stages h = 1, 2, ..., b//2 in float32 (or float64 if input is float64)
    and multiplies by 1 / sqrt(b) when normalize=True. For M=64, 1 / sqrt(64) = 0.125 = 2^-3
    is exact in IEEE-754 float32.
    """
    if x.ndim < 1:
        raise ValueError("aries-hadamard-quant: input must have at least 1 dimension")
    dim = x.shape[-1]
    b = _resolve_block(dim, block_size, cap_to_dim)
    work_dtype = torch.float64 if x.dtype == torch.float64 else torch.float32
    y = x.to(work_dtype).clone()
    if b < 2:
        return y
    orig_shape = y.shape
    n_blocks = dim // b
    y = y.reshape(*orig_shape[:-1], n_blocks, b)
    h = 1
    while h < b:
        y = y.reshape(*orig_shape[:-1], n_blocks, b // (2 * h), 2, h)
        u = y[..., 0, :]
        v = y[..., 1, :]
        y = torch.stack((u + v, u - v), dim=-2).reshape(*orig_shape[:-1], n_blocks, b)
        h <<= 1
    if normalize:
        scale = torch.tensor(1.0, dtype=work_dtype, device=y.device) / torch.sqrt(
            torch.tensor(float(b), dtype=work_dtype, device=y.device)
        )
        y = y * scale
    return y.reshape(orig_shape)


def ifwht_block(
    x: torch.Tensor,
    block_size: int = 64,
    *,
    normalize: bool = True,
    cap_to_dim: bool = False,
) -> torch.Tensor:
    """Inverse block fast Hadamard transform along the last dimension.

    Normalized Hadamard matrices are symmetric orthogonal (H^T = H, H @ H = I). When
    normalize=False, divides by block_size (exact exponent shift in IEEE-754).
    """
    if x.ndim < 1:
        raise ValueError("aries-hadamard-quant: input must have at least 1 dimension")
    b = _resolve_block(x.shape[-1], block_size, cap_to_dim)
    y = fwht_block(x, block_size=block_size, normalize=normalize, cap_to_dim=cap_to_dim)
    if not normalize and b >= 2:
        y = y / float(b)
    return y


def quantize_a8(
    x: torch.Tensor,
    *,
    scale: Optional[torch.Tensor] = None,
    eps: float = 1e-7,
) -> Tuple[torch.Tensor, torch.Tensor]:
    """Per-row dynamic symmetric INT8 activation quantization matching aries-ext quantize_input_dynamic.

    Returns (q_int8, scale_f32) where scale has shape [..., 1] when dynamically estimated.
    """
    xf = x.to(torch.float32)
    if scale is None:
        amax = xf.abs().amax(dim=-1, keepdim=True)
        sc = (amax / 127.0).clamp(min=eps)
    else:
        sc = scale.to(dtype=torch.float32, device=xf.device).clamp(min=eps)
    inv = 1.0 / sc
    q = _round_half_away(xf * inv).clamp(-128.0, 127.0).to(torch.int8)
    return q, sc


def dequant_o8(
    q: torch.Tensor,
    out_scale: torch.Tensor,
    inv_ratio: Union[float, torch.Tensor] = 1.0,
) -> torch.Tensor:
    """Device-order O8 output dequantization: q.float() * (out_scale.float() * inv_ratio.float())."""
    qf = q.to(torch.float32)
    sc = out_scale.to(dtype=torch.float32, device=qf.device)
    ir = (
        inv_ratio.to(dtype=torch.float32, device=qf.device)
        if isinstance(inv_ratio, torch.Tensor)
        else torch.tensor(float(inv_ratio), dtype=torch.float32, device=qf.device)
    )
    return qf * (sc * ir)


def quantize_a16(
    x: torch.Tensor,
    *,
    max_w_l2: float = 0.0,
    eps: float = 1e-9,
    planar: bool = False,
) -> Tuple[Union[torch.Tensor, Tuple[torch.Tensor, torch.Tensor]], torch.Tensor]:
    """Dynamic A16 activation quantization in [-32768, 32639] matching aries-ext PL_HL_S8S8.

    When max_w_l2 > 0, enforces the Cauchy-Schwarz i30 accumulator guard. When planar=True,
    returns ((hi_int8, lo_int8), dyn_scale) where q = (hi << 8) + lo; otherwise (q_int16, dyn_scale).
    """
    xf = x.to(torch.float32)
    amax = xf.abs().amax(dim=-1, keepdim=True)
    dyn = (amax / float(ARIES_A16_MAX)).clamp(min=eps)
    if max_w_l2 > 0.0:
        l2 = torch.sqrt((xf.to(torch.float64) ** 2).sum(dim=-1, keepdim=True)).to(torch.float32)
        guard_min = (l2 * float(max_w_l2)) / ARIES_ACC_I30_GUARD_MAX
        dyn = torch.maximum(dyn, guard_min).clamp(min=eps)
    inv = 1.0 / dyn
    q = _round_half_away(xf * inv).clamp(float(ARIES_A16_MIN), float(ARIES_A16_MAX)).to(torch.int32)
    if planar:
        hi = ((q + 128) >> 8).to(torch.int8)
        lo = (q - (hi.to(torch.int32) << 8)).to(torch.int8)
        return (hi, lo), dyn
    return q.to(torch.int16), dyn


def dequant_o16(
    q_or_hi: torch.Tensor,
    out_scale: torch.Tensor,
    inv_ratio: Union[float, torch.Tensor] = 1.0,
    *,
    lo: Optional[torch.Tensor] = None,
) -> torch.Tensor:
    """Device-order O16 output dequantization from int16/int32 or planar (hi_int8, lo_int8) lanes."""
    if lo is not None:
        q = (q_or_hi.to(torch.int8).to(torch.int32) << 8) + lo.to(torch.int8).to(torch.int32)
    else:
        q = q_or_hi.to(torch.int32)
    qf = q.to(torch.float32)
    sc = out_scale.to(dtype=torch.float32, device=qf.device)
    ir = (
        inv_ratio.to(dtype=torch.float32, device=qf.device)
        if isinstance(inv_ratio, torch.Tensor)
        else torch.tensor(float(inv_ratio), dtype=torch.float32, device=qf.device)
    )
    return qf * (sc * ir)


def quantize_w4(
    weight: torch.Tensor,
    *,
    group_size: Optional[int] = None,
    pack: bool = False,
    eps: float = 1e-8,
) -> Tuple[torch.Tensor, torch.Tensor]:
    """Per-channel or per-group symmetric INT4 quantization in [-7, 7] matching mxcc-quant.

    When group_size is None, quantizes per row along the last dimension (scale shape [..., 1]).
    When group_size is set, quantizes groups of length group_size along the last dimension
    (scale shape [..., K // group_size]). When pack=True, packs pairs of signed 4-bit two's
    complement nibbles into uint8 (even index in low nibble, odd index in high nibble).
    """
    wf = weight.to(torch.float32)
    k = wf.shape[-1]
    if group_size is None:
        amax = wf.abs().amax(dim=-1, keepdim=True)
        sc = (amax / 7.0).clamp(min=eps)
        q = _round_half_away(wf / sc).clamp(-7.0, 7.0).to(torch.int8)
    else:
        if group_size < 1 or k % group_size != 0:
            raise ValueError(
                f"aries-hadamard-quant: last dimension {k} is not divisible by group_size={group_size}"
            )
        grouped = wf.reshape(*wf.shape[:-1], k // group_size, group_size)
        amax = grouped.abs().amax(dim=-1, keepdim=True)
        sc_g = (amax / 7.0).clamp(min=eps)
        q = _round_half_away(grouped / sc_g).clamp(-7.0, 7.0).to(torch.int8).reshape(wf.shape)
        sc = sc_g.squeeze(-1)

    if pack:
        if k % 2 != 0:
            raise ValueError(f"aries-hadamard-quant: nibble packing requires even K, got {k}")
        lo = q[..., 0::2].to(torch.uint8) & 0x0F
        hi = (q[..., 1::2].to(torch.uint8) & 0x0F) << 4
        return (lo | hi), sc
    return q, sc


def dequant_w4(
    q: torch.Tensor,
    scale: torch.Tensor,
    *,
    group_size: Optional[int] = None,
    packed: Optional[bool] = None,
) -> torch.Tensor:
    """Dequantize signed int8 or packed uint8 W4 weights back to float32."""
    is_packed = (q.dtype == torch.uint8) if packed is None else packed
    if is_packed:
        u = q.to(torch.uint8)
        lo = ((u & 0x0F).to(torch.int8) << 4) >> 4
        hi = ((u >> 4).to(torch.int8) << 4) >> 4
        q_i8 = torch.stack((lo, hi), dim=-1).reshape(*u.shape[:-1], u.shape[-1] * 2)
    else:
        q_i8 = q.to(torch.int8)

    qf = q_i8.to(torch.float32)
    sc = scale.to(dtype=torch.float32, device=qf.device)
    if group_size is not None:
        k = qf.shape[-1]
        if k % group_size != 0:
            raise ValueError(
                f"aries-hadamard-quant: unpacked K={k} is not divisible by group_size={group_size}"
            )
        n_groups = k // group_size
        return (qf.reshape(*qf.shape[:-1], n_groups, group_size) * sc.unsqueeze(-1)).reshape(qf.shape)
    if sc.ndim == qf.ndim - 1:
        sc = sc.unsqueeze(-1)
    return qf * sc


def hadamard_linear(
    x: torch.Tensor,
    weight: torch.Tensor,
    bias: Optional[torch.Tensor] = None,
    *,
    block_size: int = 64,
    group_size: Optional[int] = None,
    w_bits: int = 4,
    a_bits: int = 8,
    out_bits: int = 16,
) -> torch.Tensor:
    """Hadamard-rotated quantized linear y = (x H) @ (W H)^T + b matching the ARIES W4A8O16/O8 pipeline.

    x: [..., in_features]; weight: [out_features, in_features]; bias: optional [out_features].
    Supports w_bits in {4, 8}, a_bits in {8, 16}, out_bits in {8, 16, 32}.
    """
    if weight.ndim != 2:
        raise ValueError(f"aries-hadamard-quant: weight must be 2D [out, in], got {list(weight.shape)}")
    out_features, in_features = weight.shape
    if x.shape[-1] != in_features:
        raise ValueError(
            f"aries-hadamard-quant: x [..., {x.shape[-1]}] does not match weight in_features={in_features}"
        )
    if bias is not None and tuple(bias.shape) != (out_features,):
        raise ValueError(f"aries-hadamard-quant: bias {list(bias.shape)} does not match out_features={out_features}")
    if w_bits not in (4, 8):
        raise ValueError(f"aries-hadamard-quant: w_bits must be 4 or 8, got {w_bits}")
    if a_bits not in (8, 16):
        raise ValueError(f"aries-hadamard-quant: a_bits must be 8 or 16, got {a_bits}")
    if out_bits not in (8, 16, 32):
        raise ValueError(f"aries-hadamard-quant: out_bits must be 8, 16, or 32, got {out_bits}")

    x_rot = fwht_block(x, block_size=block_size) if block_size > 1 else x.to(torch.float32)
    w_rot = fwht_block(weight, block_size=block_size) if block_size > 1 else weight.to(torch.float32)

    if w_bits == 4:
        qw, sw = quantize_w4(w_rot, group_size=group_size, pack=False)
        w_deq = dequant_w4(qw, sw, group_size=group_size, packed=False)
    else:
        if group_size is None:
            amax = w_rot.abs().amax(dim=-1, keepdim=True)
            sw = (amax / 127.0).clamp(min=1e-8)
            qw = _round_half_away(w_rot / sw).clamp(-127.0, 127.0).to(torch.int8)
            w_deq = qw.to(torch.float32) * sw
        else:
            if in_features % group_size != 0:
                raise ValueError(
                    f"aries-hadamard-quant: in_features={in_features} not divisible by group_size={group_size}"
                )
            g = w_rot.reshape(out_features, in_features // group_size, group_size)
            sw = (g.abs().amax(dim=-1, keepdim=True) / 127.0).clamp(min=1e-8)
            qw = _round_half_away(g / sw).clamp(-127.0, 127.0).to(torch.int8)
            w_deq = (qw.to(torch.float32) * sw).reshape(out_features, in_features)

    if a_bits == 8:
        qa, sa = quantize_a8(x_rot)
        x_deq = qa.to(torch.float32) * sa
    else:
        (hi_a, lo_a), sa = quantize_a16(x_rot, planar=True)
        x_deq = dequant_o16(hi_a, sa, 1.0, lo=lo_a)

    # Exact float64 accumulation over quantized integer products, then ARIES O8/O16 output staging.
    acc = (x_deq.to(torch.float64) @ w_deq.to(torch.float64).T).to(torch.float32)
    if out_bits == 8:
        qo, so = quantize_a8(acc)
        y = dequant_o8(qo, so, 1.0)
    elif out_bits == 16:
        (hi_o, lo_o), so = quantize_a16(acc, planar=True)
        y = dequant_o16(hi_o, so, 1.0, lo=lo_o)
    else:
        y = acc

    if bias is not None:
        y = y + bias.to(dtype=torch.float32, device=y.device)
    return y


def reference(
    x: torch.Tensor,
    weight: torch.Tensor,
    bias: Optional[torch.Tensor] = None,
) -> torch.Tensor:
    """Exact float64 linear reference: x @ weight^T + bias."""
    y = x.to(torch.float64) @ weight.to(torch.float64).T
    if bias is not None:
        y = y + bias.to(dtype=torch.float64, device=y.device)
    return y
