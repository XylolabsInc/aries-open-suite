# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "kernels",
#     "torch",
# ]
# ///
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""aries-hadamard-quant: block Hadamard rotation and W4A8O16 linear against float64 torch.

  python example.py
"""

import torch
from kernels import get_kernel

REPO = "Xylolabs/hadamard-quant-Mobilint-ARIES"
hq = get_kernel(REPO, version=1, backend="cpu", trust_remote_code=[REPO])

g = torch.Generator().manual_seed(0)
x = torch.randn(4, 256, generator=g)
x[:, :2] *= 16.0  # channel outliers spread across the 64-wide Hadamard block
w = torch.randn(128, 256, generator=g) * 0.05

y = hq.hadamard_linear(x, w, block_size=64, group_size=64, w_bits=4, a_bits=8, out_bits=16)
ref = hq.reference(x, w)
cos = torch.nn.functional.cosine_similarity(y.double().flatten(), ref.flatten(), dim=0).item()
print(f"aries-hadamard-quant W4A8O16 (M=64, g=64): cosine={cos:.6f}")
assert cos > 0.99, cos
