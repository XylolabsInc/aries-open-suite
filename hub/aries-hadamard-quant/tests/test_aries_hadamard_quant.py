# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""Tests for Xylolabs/hadamard-quant-Mobilint-ARIES loaded via kernels.get_kernel."""

import struct

import kernels
import pytest
import torch

REPO = "Xylolabs/hadamard-quant-Mobilint-ARIES"
hq = kernels.get_kernel(REPO, version=1, backend="cpu", trust_remote_code=[REPO])


def _f32_bits(val: float) -> int:
    return struct.unpack("<I", struct.pack("<f", val))[0]


@pytest.mark.parametrize("block_size", [64, 128])
def test_fwht_unnormalized_zero_ulp_roundtrip(block_size):
    g = torch.Generator().manual_seed(block_size)
    # Exact dyadic values (multiples of 1/16) guarantee exact IEEE-754 sums with 0-ULP round-trip
    x = torch.randint(-32, 33, (4, 256), generator=g).to(torch.float32) / 16.0
    y = hq.fwht_block(x, block_size=block_size, normalize=False)
    z = hq.ifwht_block(y, block_size=block_size, normalize=False)
    assert torch.equal(z.view(torch.int32), x.view(torch.int32))


def test_fwht_m64_normalized_zero_ulp_roundtrip():
    # For M=64, 1/sqrt(64) = 0.125 = 2^-3 is exact in IEEE-754 float32
    g = torch.Generator().manual_seed(7)
    x = torch.randint(-16, 17, (3, 192), generator=g).to(torch.float32) / 8.0
    y = hq.fwht_block(x, block_size=64, normalize=True)
    z = hq.ifwht_block(y, block_size=64, normalize=True)
    assert torch.equal(z.view(torch.int32), x.view(torch.int32))


@pytest.mark.parametrize("block_size", [64, 128])
def test_fwht_orthogonality_and_dot_invariance(block_size):
    g = torch.Generator().manual_seed(100 + block_size)
    x = torch.randn(5, 256, generator=g)
    w = torch.randn(32, 256, generator=g)
    xr = hq.fwht_block(x, block_size=block_size)
    wr = hq.fwht_block(w, block_size=block_size)
    ref = x.double() @ w.double().T
    rot = xr.double() @ wr.double().T
    err = ((rot - ref).norm() / ref.norm()).item()
    assert err < 1e-6, err
    rec = hq.ifwht_block(xr, block_size=block_size)
    rec_err = (rec - x).abs().max().item()
    assert rec_err < 1e-5, rec_err


def test_dequant_o8_matches_aries_ext_golden_bits():
    # Exact bit vector from aries-open-runtime/crates/aries-ext/src/pack_llm.rs
    q = torch.tensor([37], dtype=torch.int8)
    sc = torch.tensor([0.31], dtype=torch.float32)
    out = hq.dequant_o8(q, sc, 0.7)
    assert _f32_bits(out.item()) == 0x410076C8


def test_quantize_a8_and_a16_planar_roundtrip():
    g = torch.Generator().manual_seed(19)
    x = torch.randn(6, 128, generator=g) * 3.0
    q8, s8 = hq.quantize_a8(x)
    assert q8.dtype == torch.int8 and q8.shape == x.shape
    x8 = hq.dequant_o8(q8, s8, 1.0)
    assert ((x8 - x).norm() / x.norm()).item() < 0.02

    (hi, lo), s16 = hq.quantize_a16(x, max_w_l2=2.0, planar=True)
    assert hi.dtype == torch.int8 and lo.dtype == torch.int8
    x16 = hq.dequant_o16(hi, s16, 1.0, lo=lo)
    assert ((x16 - x).norm() / x.norm()).item() < 1e-4


@pytest.mark.parametrize("group_size", [None, 64, 128])
@pytest.mark.parametrize("pack", [False, True])
def test_quantize_dequant_w4(group_size, pack):
    g = torch.Generator().manual_seed(33)
    w = torch.randn(64, 256, generator=g) * 0.1
    q, sc = hq.quantize_w4(w, group_size=group_size, pack=pack)
    if pack:
        assert q.dtype == torch.uint8 and q.shape == (64, 128)
    else:
        assert q.dtype == torch.int8 and q.shape == (64, 256)
        assert q.min().item() >= -7 and q.max().item() <= 7
    wd = hq.dequant_w4(q, sc, group_size=group_size)
    assert wd.shape == w.shape and wd.dtype == torch.float32
    cos = torch.nn.functional.cosine_similarity(wd.flatten(), w.flatten(), dim=0).item()
    assert cos > 0.99, cos


@pytest.mark.parametrize("block_size", [64, 128])
@pytest.mark.parametrize("out_bits", [8, 16])
def test_hadamard_linear_outlier_mitigation(block_size, out_bits):
    g = torch.Generator().manual_seed(51)
    x = torch.randn(8, 256, generator=g)
    x[:, :2] *= 20.0
    w = torch.randn(128, 256, generator=g) * 0.05
    b = torch.randn(128, generator=g) * 0.02
    y = hq.hadamard_linear(x, w, b, block_size=block_size, group_size=64, w_bits=4, a_bits=8, out_bits=out_bits)
    ref = hq.reference(x, w, b)
    cos = torch.nn.functional.cosine_similarity(y.double().flatten(), ref.flatten(), dim=0).item()
    assert cos > 0.99, (block_size, out_bits, cos)


def test_refusals():
    with pytest.raises(ValueError):
        hq.fwht_block(torch.zeros(2, 100), block_size=64)
    with pytest.raises(ValueError):
        hq.fwht_block(torch.zeros(2, 64), block_size=48)
    with pytest.raises(ValueError):
        hq.hadamard_linear(torch.zeros(2, 64), torch.zeros(64, 64), w_bits=3)
    assert hq.hadamard_block_for_dim(192, 128) == 64
