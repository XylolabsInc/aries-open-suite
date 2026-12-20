# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "kernels",
#     "numpy",
#     "torch",
# ]
# ///
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""aries-fused-mlp: compile a fused 2-layer MLP to .mxq, run mxcc validate + mxcc sim, and compare with float64.

  MXCC_BIN=/path/to/mxcc python example.py
"""

import torch
from kernels import get_kernel

REPO = "Xylolabs/fused-mlp-Mobilint-ARIES"
fused = get_kernel(REPO, version=1, backend="cpu", trust_remote_code=[REPO])

g = torch.Generator().manual_seed(0)
w1 = torch.randn(128, 64, generator=g) * 0.1
b1 = torch.randn(128, generator=g) * 0.05
w2 = torch.randn(64, 128, generator=g) * 0.1
b2 = torch.randn(64, generator=g) * 0.05
calib = torch.randn(16, 64, generator=g)
x = torch.randn(1, 64, generator=g)

with fused.prepare_mlp(w1, w2, b1, b2, bits=8, quant="mse", mode="single", calib=calib) as mod:
    rep = fused.validate(mod)
    y = fused.mlp(x, mod, backend="sim")
    ref = fused.reference(x, mod)
    cos = torch.nn.functional.cosine_similarity(y.double().flatten(), ref.flatten(), dim=0).item()
    print(f"aries-fused-mlp example: MXQv{rep['format_version']} words={rep['words']} cosine={cos:.6f}")
    assert rep["passed"] and cos > 0.99, (rep, cos)
