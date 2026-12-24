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
    <source media="(prefers-color-scheme: dark)" srcset="https://huggingface.co/kernels/Xylolabs/gemm-Mobilint-ARIES/resolve/main/assets/xylolabs-lockup-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="https://huggingface.co/kernels/Xylolabs/gemm-Mobilint-ARIES/resolve/main/assets/xylolabs-lockup.svg">
    <img class="mx-auto" alt="Xylolabs" src="https://huggingface.co/kernels/Xylolabs/gemm-Mobilint-ARIES/resolve/main/assets/xylolabs-lockup.svg" width="256" height="40">
  </picture>
  <h1>gemm-Mobilint-ARIES</h1>
</div>

Compile a linear projection to Mobilint ARIES MXQ with INT8 or packed INT4 weights. The package uses [aries-open-compiler](https://github.com/XylolabsInc/aries-open-compiler) for packing, validation, and simulation on the host.

## Usage

```python
import torch
from kernels import get_kernel

repo = "Xylolabs/gemm-Mobilint-ARIES"
op = get_kernel(repo, version=1, backend="cpu", trust_remote_code=[repo])
weight = op.prepare_weight(
    torch.randn(128, 64) * 0.1,
    torch.randn(128) * 0.05,
    calib=torch.randn(16, 64),
    bits=8,
)
y = op.linear(torch.randn(1, 64), weight, backend="sim")
```

`prepare_weight` accepts weights in `[out, in]` order, optional bias and calibration samples, and MXQ version 7 or 8. Choose `mse`, `minmax`, `gptq`, or `smoothquant` for weight quantization. `linear` takes float input and returns float32. `reference` evaluates the original float weights in float64.

Install `torch` and `numpy` alongside `kernels`. Put `mxcc` on `PATH` or set `MXCC_BIN`.

The compiled files are for the simulator. To run a layer on an MLA100, export it to ONNX and use [onnx-pack-Mobilint-ARIES](https://huggingface.co/kernels/Xylolabs/onnx-pack-Mobilint-ARIES).

## License

Apache License 2.0. See `LICENSE.txt` and `NOTICE.txt` in the build.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
