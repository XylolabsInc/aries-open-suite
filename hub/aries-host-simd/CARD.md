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
    <source media="(prefers-color-scheme: dark)" srcset="https://huggingface.co/kernels/Xylolabs/host-simd-Mobilint-ARIES/resolve/main/assets/xylolabs-lockup-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="https://huggingface.co/kernels/Xylolabs/host-simd-Mobilint-ARIES/resolve/main/assets/xylolabs-lockup.svg">
    <img class="mx-auto" alt="Xylolabs" src="https://huggingface.co/kernels/Xylolabs/host-simd-Mobilint-ARIES/resolve/main/assets/xylolabs-lockup.svg" width="256" height="40">
  </picture>
  <h1>host-simd-Mobilint-ARIES</h1>
</div>

Run the SIMD tensor operations used by [aries-open-runtime](https://github.com/XylolabsInc/aries-open-runtime/tree/v0.1.1) on the CPU. It covers normalization, attention, gated activations, and quantization.

## Usage

```python
import torch
from kernels import get_kernel

repo = "Xylolabs/host-simd-Mobilint-ARIES"
op = get_kernel(repo, version=1, backend="cpu", trust_remote_code=[repo])
x = torch.randn(2, 128)
rotated = op.fwht(x, block_size=64)
torch.testing.assert_close(op.fwht(rotated, block_size=64), x)
```

`rms_norm`, `layer_norm`, `softmax`, `rope`, and the normalized block FWHT apply along the last axis. The package also exports `dot`, `axpy`, `swiglu`, and `geglu`. Pass `gqa_decode` queries in `[heads, width]` order and K/V caches in `[kv_heads, stride, width]` order. `gdn_step` takes a head's query, key, value, and square recurrent state and returns the output and updated state. Use `quantize_i8` and `dequantize_i8` for affine INT8 with per-tensor or per-channel scales. `pack_f16` and `unpack_f16` convert between float32 and float16.

Install `torch` alongside `kernels` and put Rust 1.100 or later on `PATH`. The first operation compiles the included library for the host. Math operations take float32 CPU tensors and use NEON, AVX2, or AVX-512 where the runtime has a matching implementation.

## License

Apache License 2.0. See `LICENSE.txt` and `NOTICE.txt` in the build.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
