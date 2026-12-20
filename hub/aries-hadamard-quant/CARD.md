---
library_name: kernels
license: apache-2.0
tags:
- kernels
- mobilint
- aries
- mla100
- npu
---

# aries-hadamard-quant

Pure-PyTorch block Hadamard rotation (`M=64` / `M=128`) and symmetric A8, A16, W4, O8, and O16 quantization matching
the Mobilint ARIES (MLA100) pipeline in `aries-open-runtime/crates/aries-ext` from
[aries-open-suite](https://github.com/XylolabsInc/aries-open-suite).

## Requirements

- Python 3.10+ and `torch` (no external binaries or NPU driver needed).
- Last tensor dimension divisible by the chosen `block_size` (default `64` or `128`).

## Usage

```sh
pip install kernels torch
```

```python
import torch
from kernels import get_kernel

hq = get_kernel("{{ repo_id }}", version={{ version }}, backend="cpu", trust_remote_code=["{{ repo_id }}"])
x = torch.randn(4, 256)
w = torch.randn(128, 256) * 0.05
y = hq.hadamard_linear(x, w, block_size=64, group_size=64, w_bits=4, a_bits=8, out_bits=16)
```

The Hub does not mark Xylolabs as a trusted kernel publisher, so `kernels` 0.19 and later require `trust_remote_code`
to name the repository as shown.

## API

| Function | Inputs | Output | Purpose |
| --- | --- | --- | --- |
| `hadamard_block_for_dim(dim, max_block=64)` | int, int | int | Largest power-of-two block up to `max_block` dividing `dim` |
| `fwht_block(x, block_size=64, *, normalize=True, cap_to_dim=False)` | float `[..., K]` | float `[..., K]` | Block fast Hadamard transform matching `fwht_blocks_inplace` |
| `ifwht_block(x, block_size=64, *, normalize=True, cap_to_dim=False)` | float `[..., K]` | float `[..., K]` | Inverse block fast Hadamard transform |
| `quantize_a8(x, *, scale=None, eps=1e-7)` | float `[..., K]` | `(int8, scale)` | Per-row symmetric INT8 activation quantization (`round` half-away) |
| `dequant_o8(q, out_scale, inv_ratio=1.0)` | int8, float, float | float32 | Device-order O8 dequantization `q * (out_scale * inv_ratio)` |
| `quantize_a16(x, *, max_w_l2=0.0, eps=1e-9, planar=False)` | float `[..., K]` | `(int16 or (hi, lo), scale)` | Dynamic A16 (`[-32768, 32639]`) quantization with optional `PL_HL_S8S8` split |
| `dequant_o16(q_or_hi, out_scale, inv_ratio=1.0, *, lo=None)` | int16/int32 or `(hi, lo)` | float32 | O16 dequantization from int16/int32 or planar `(hi, lo)` lanes |
| `quantize_w4(weight, *, group_size=None, pack=False, eps=1e-8)` | float `[..., K]` | `(int8 or uint8, scale)` | Per-channel or per-group symmetric INT4 (`[-7, 7]`) quantization and optional nibble packing |
| `dequant_w4(q, scale, *, group_size=None, packed=None)` | int8/uint8, float | float32 | Unpack and dequantize W4 weights |
| `hadamard_linear(x, weight, bias=None, *, block_size=64, group_size=None, w_bits=4, a_bits=8, out_bits=16)` | float `[..., K]`, `[N, K]` | float32 `[..., N]` | Full Hadamard-rotated W4/W8 x A8/A16 -> O8/O16 linear layer |
| `reference(x, weight, bias=None)` | float `[..., K]`, `[N, K]` | float64 `[..., N]` | Exact float64 `x @ weight^T + bias` reference |

## License

Apache License 2.0 (`LICENSE.txt`, `NOTICE.txt`). Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
