# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""Tests for Xylolabs/fused-mlp-Mobilint-ARIES loaded via kernels.get_kernel."""

import kernels
import pytest
import torch

REPO = "Xylolabs/fused-mlp-Mobilint-ARIES"
fused = kernels.get_kernel(REPO, version=1, backend="cpu", trust_remote_code=[REPO])


def _cos(y: torch.Tensor, r: torch.Tensor) -> float:
    return torch.nn.functional.cosine_similarity(y.double().flatten(), r.double().flatten(), dim=0).item()


@pytest.mark.parametrize("bits", [8, 4])
def test_mlp_compile_validate_sim(bits):
    g = torch.Generator().manual_seed(20 + bits)
    w1 = torch.randn(128, 64, generator=g) * 0.1
    b1 = torch.randn(128, generator=g) * 0.05
    w2 = torch.randn(64, 128, generator=g) * 0.1
    b2 = torch.randn(64, generator=g) * 0.05
    calib = torch.randn(16, 64, generator=g)
    x = torch.randn(2, 64, generator=g)

    with fused.prepare_mlp(w1, w2, b1, b2, bits=bits, quant="mse", mode="single", calib=calib) as mod:
        rep = fused.validate(mod)
        assert rep["passed"] and rep["errors"] == 0
        y = fused.mlp(x, mod, backend="sim")
        assert y.shape == (2, 64)
        cos = _cos(y, fused.reference(x, mod))
        print(f"ok aries-fused-mlp mlp bits={bits}: cos={cos:.6f}", flush=True)
        assert cos > (0.99 if bits == 8 else 0.96), cos
        with pytest.raises(ValueError, match="onnx-pack-Mobilint-ARIES"):
            fused.mlp(x, mod, backend="device")


def test_swiglu_compile_validate_sim():
    g = torch.Generator().manual_seed(41)
    wg = torch.randn(128, 64, generator=g) * 0.1
    wu = torch.randn(128, 64, generator=g) * 0.1
    wd = torch.randn(64, 128, generator=g) * 0.1
    calib = torch.randn(16, 1, 64, generator=g)
    x = torch.randn(1, 1, 64, generator=g)

    with fused.prepare_swiglu(wg, wu, wd, seq_len=1, bits=8, quant="mse", mode="single", calib=calib) as mod:
        rep = fused.validate(mod)
        assert rep["passed"] and rep["errors"] == 0
        y = fused.mlp(x, mod, backend="sim")
        assert y.shape == (1, 1, 64)
        cos = _cos(y, fused.reference(x, mod))
        print(f"ok aries-fused-mlp swiglu: cos={cos:.6f}", flush=True)
        assert cos > 0.99, cos


def test_conv_bn_relu_compile_validate_sim():
    g = torch.Generator().manual_seed(61)
    cw = torch.randn(32, 8, 3, 3, generator=g) * 0.1
    cb = torch.randn(32, generator=g) * 0.05
    bns = torch.ones(32) * 1.1
    bnb = torch.randn(32, generator=g) * 0.05
    bnm = torch.randn(32, generator=g) * 0.02
    bnv = torch.ones(32) * 0.9
    calib = torch.randn(8, 8, 8, 8, generator=g)
    x = torch.randn(1, 8, 8, 8, generator=g)

    with fused.prepare_conv_bn_act(
        cw, cb, bn_scale=bns, bn_bias=bnb, bn_mean=bnm, bn_var=bnv, input_hw=(8, 8), calib=calib
    ) as mod:
        rep = fused.validate(mod)
        assert rep["passed"] and rep["errors"] == 0
        y = fused.mlp(x, mod, backend="sim")
        assert y.shape == (1, 32, 8, 8)
        cos = _cos(y, fused.reference(x, mod))
        print(f"ok aries-fused-mlp conv_bn_relu: cos={cos:.6f}", flush=True)
        assert cos > 0.995, cos


def test_refusals():
    with pytest.raises(ValueError):
        fused.prepare_mlp(torch.zeros(64, 64), torch.zeros(64, 32))
    with pytest.raises(ValueError):
        fused.prepare_mlp(torch.zeros(64, 64), torch.zeros(64, 64), bits=2)
