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

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://huggingface.co/kernels/Xylolabs/fused-mlp-Mobilint-ARIES/resolve/main/assets/xylolabs-lockup-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="https://huggingface.co/kernels/Xylolabs/fused-mlp-Mobilint-ARIES/resolve/main/assets/xylolabs-lockup.svg">
    <img class="mx-auto" alt="Xylolabs" src="https://huggingface.co/kernels/Xylolabs/fused-mlp-Mobilint-ARIES/resolve/main/assets/xylolabs-lockup.svg" width="256" height="40">
  </picture>
  <h1>fused-mlp-Mobilint-ARIES</h1>
</div>

Compile an MLP, SwiGLU, or convolution block to Mobilint ARIES MXQ. This package builds the ONNX operators in Python and calls [aries-open-compiler](https://github.com/XylolabsInc/aries-open-compiler) for fusion and lowering.

## Usage

```python
import torch
from kernels import get_kernel

repo = "Xylolabs/fused-mlp-Mobilint-ARIES"
op = get_kernel(repo, version=1, backend="cpu", trust_remote_code=[repo])
block = op.prepare_mlp(
    torch.randn(128, 64) * 0.1,
    torch.randn(64, 128) * 0.1,
    calib=torch.randn(16, 64),
)
y = op.mlp(torch.randn(1, 64), block, backend="sim")
```

`prepare_mlp` accepts a pair of linear weights and optional biases. Use `prepare_swiglu` for gate, up, and down weights or `prepare_conv_bn_act` for convolution, batch normalization, and activation. All three return a compiled block that can be passed to `mlp`, `validate`, or `reference`.

Install `torch` and `numpy` alongside `kernels`. Put `mxcc` on `PATH` or set `MXCC_BIN`.

The compiled files are for the simulator. To run a layer on an MLA100, export it to ONNX and use [onnx-pack-Mobilint-ARIES](https://huggingface.co/kernels/Xylolabs/onnx-pack-Mobilint-ARIES).

## License

Apache License 2.0. See `LICENSE.txt` and `NOTICE.txt` in the build.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
