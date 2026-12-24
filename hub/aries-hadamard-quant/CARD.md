---
library_name: kernels
license: apache-2.0
tags:
- kernels
- mobilint
- aries
- mla100
---

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://huggingface.co/kernels/Xylolabs/hadamard-quant-Mobilint-ARIES/resolve/main/assets/xylolabs-lockup-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="https://huggingface.co/kernels/Xylolabs/hadamard-quant-Mobilint-ARIES/resolve/main/assets/xylolabs-lockup.svg">
    <img class="mx-auto" alt="Xylolabs" src="https://huggingface.co/kernels/Xylolabs/hadamard-quant-Mobilint-ARIES/resolve/main/assets/xylolabs-lockup.svg" width="256" height="40">
  </picture>
  <h1>hadamard-quant-Mobilint-ARIES</h1>
</div>

Rotate and quantize tensors on the CPU using the conventions in [aries-open-runtime](https://github.com/XylolabsInc/aries-open-runtime/tree/v0.1.1). The package includes helpers for activation quantization, INT4 weights, and output dequantization.

## Usage

```python
import torch
from kernels import get_kernel

repo = "Xylolabs/hadamard-quant-Mobilint-ARIES"
op = get_kernel(repo, version=1, backend="cpu", trust_remote_code=[repo])
x = torch.randn(4, 256)
rotated = op.fwht_block(x, block_size=64)
a8, scale = op.quantize_a8(rotated)
y = op.hadamard_linear(x, torch.randn(128, 256) * 0.05, block_size=64, group_size=64)
```

`fwht_block` and `ifwht_block` operate along the last dimension. Use a width divisible by the block size. With `planar=True`, `quantize_a16` returns separate high and low byte lanes, and `dequant_o16` accepts them through `lo=`. `quantize_w4` can group values along the input axis and pack two nibbles per byte. The resulting bytes are useful for host processing, and `hadamard_linear` runs a float32 host calculation with quantized operands.

Install `torch` alongside `kernels`. The package runs in PyTorch.

## License

Apache License 2.0. See `LICENSE.txt` and `NOTICE.txt` in the build.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
