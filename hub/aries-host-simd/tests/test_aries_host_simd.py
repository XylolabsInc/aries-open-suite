# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
import pytest
import torch
import torch.nn.functional as F
from kernels import get_kernel

REPO = "Xylolabs/host-simd-Mobilint-ARIES"
op = get_kernel(REPO, version=1, backend="cpu", trust_remote_code=[REPO])


def test_native_math_and_noncontiguous_input():
    rng = torch.Generator().manual_seed(10)
    x = torch.randn(37, 4, generator=rng).T
    y = torch.randn(x.shape, generator=rng)
    w = torch.randn(37, generator=rng)
    assert not x.is_contiguous()
    assert op.dot(x, y) == pytest.approx((x * y).sum().item(), abs=1e-5)
    torch.testing.assert_close(op.axpy(y, x, 0.25), y + 0.25 * x)
    torch.testing.assert_close(op.rms_norm(x, w), F.rms_norm(x, (37,), w, eps=1e-5))
    torch.testing.assert_close(op.layer_norm(x, w, w), F.layer_norm(x, (37,), w, w))
    torch.testing.assert_close(op.softmax(x), x.softmax(-1), atol=2e-6, rtol=2e-5)
    torch.testing.assert_close(op.swiglu(x, y), F.silu(x) * y, atol=3e-6, rtol=2e-5)
    torch.testing.assert_close(op.geglu(x, y), F.gelu(x, approximate="tanh") * y, atol=3e-6, rtol=2e-5)


@pytest.mark.parametrize("block", [1, 8, 64, 128])
def test_fwht_matches_orthogonal_hadamard_matrix(block):
    basis = torch.ones((1, 1))
    while len(basis) < block:
        basis = torch.cat((torch.cat((basis, basis), 1), torch.cat((basis, -basis), 1)), 0)
    x = torch.linspace(-1.0, 1.0, 4 * block).reshape(2, 2 * block)
    expected = (x.double().reshape(-1, block) @ (basis.double() / block**0.5)).float().reshape_as(x)
    rotated = op.fwht(x, block)
    torch.testing.assert_close(rotated, expected, atol=5e-7, rtol=3e-6)
    torch.testing.assert_close(op.fwht(rotated, block), x)


def test_rope_gqa_and_recurrent_step():
    rng = torch.Generator().manual_seed(24)
    width = 18
    q = torch.randn(4, width, generator=rng)
    k, v = torch.randn(2, 2, 7, width, generator=rng)
    phase = torch.randn(width // 2, generator=rng)
    r0, r1 = q.chunk(2, dim=-1)
    torch.testing.assert_close(
        op.rope(q, phase.cos(), phase.sin()),
        torch.cat((r0 * phase.cos() - r1 * phase.sin(), r1 * phase.cos() + r0 * phase.sin()), dim=-1),
    )
    scores = torch.einsum("hd,htd->ht", q, k[:, :5].repeat_interleave(2, dim=0)) / width**0.5
    expected = torch.einsum("ht,htd->hd", (scores / 6).tanh().mul(6).softmax(-1), v[:, :5].repeat_interleave(2, dim=0))
    torch.testing.assert_close(op.gqa_decode(q, k, v, seq_len=5, softcap=6), expected, atol=3e-6, rtol=2e-5)

    q, k, v = q[0], k[0, 0], v[0, 0]
    state = torch.randn(width, width, generator=rng)
    old_state = state.clone()
    output, new_state = op.gdn_step(q, k, v, state, 0.25, 0.5)
    q_norm = q / (q.square().sum() + 1e-6).sqrt()
    k_norm = k / (k.square().sum() + 1e-6).sqrt()
    expected_state = 0.25 * state
    expected_state += torch.outer(0.5 * (v - expected_state @ k_norm), k_norm)
    torch.testing.assert_close(new_state, expected_state)
    torch.testing.assert_close(output, expected_state @ q_norm)
    torch.testing.assert_close(state, old_state)


def test_input_validation():
    with pytest.raises(ValueError, match="power of two"):
        op.fwht(torch.ones(4, 8), 3)
    with pytest.raises(ValueError, match="even"):
        op.rope(torch.ones(4, 7), torch.ones(3), torch.ones(3))
    with pytest.raises(ValueError, match="KV heads"):
        op.gqa_decode(torch.ones(3, 8), torch.ones(2, 4, 8), torch.ones(2, 4, 8))
    with pytest.raises(ValueError, match="dtype"):
        op.softmax(torch.ones(3, dtype=torch.float64))


@pytest.mark.parametrize("channels", [1, 3, 7, 16])
def test_affine_quant_and_f16_conversions(channels):
    x = torch.linspace(-32.0, 32.0, 35 * channels).reshape(35, channels)
    scales = torch.linspace(0.125, 0.5, channels)
    expected = ((x / scales).round() + 3).clamp(-128, 127).to(torch.int8)
    q = op.quantize_i8(x, scales, 3)
    torch.testing.assert_close(q, expected, atol=0, rtol=0)
    torch.testing.assert_close(op.dequantize_i8(q, scales, 3), (expected.float() - 3) * scales, atol=0, rtol=0)
    x = torch.tensor([-1e10, -0.0, 2.0**-24, 2.0**-25, 1e-4, 1e10]).repeat(5)
    half = op.pack_f16(x)
    torch.testing.assert_close(half.view(torch.int16), x.half().view(torch.int16), atol=0, rtol=0)
    torch.testing.assert_close(op.unpack_f16(half), x.half().float(), atol=0, rtol=0)
