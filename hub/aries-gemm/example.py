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
"""aries-gemm: compile an INT8 GEMM to .mxq, run mxcc validate + mxcc sim, and compare with float64.

  MXCC_BIN=/path/to/mxcc python example.py
"""

import torch
from kernels import get_kernel

REPO = "Xylolabs/gemm-Mobilint-ARIES"
aries_gemm = get_kernel(REPO, version=1, backend="cpu", trust_remote_code=[REPO])

g = torch.Generator().manual_seed(0)
w = torch.randn(128, 64, generator=g) * 0.1
b = torch.randn(128, generator=g) * 0.05
calib = torch.randn(16, 64, generator=g)
x = torch.randn(1, 64, generator=g)

with aries_gemm.prepare_weight(w, b, bits=8, quant="mse", mode="single", mxq_version=7, calib=calib) as compiled:
    rep = aries_gemm.validate(compiled)
    y = aries_gemm.linear(x, compiled, backend="sim")
    ref = aries_gemm.reference(x, compiled)
    cos = torch.nn.functional.cosine_similarity(y.double().flatten(), ref.flatten(), dim=0).item()
    print(f"aries-gemm example: MXQv{rep['format_version']} words={rep['words']} cosine={cos:.6f}")
    assert rep["passed"] and cos > 0.99, (rep, cos)
