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
    <source media="(prefers-color-scheme: dark)" srcset="https://huggingface.co/kernels/Xylolabs/onnx-pack-Mobilint-ARIES/resolve/main/assets/xylolabs-lockup-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="https://huggingface.co/kernels/Xylolabs/onnx-pack-Mobilint-ARIES/resolve/main/assets/xylolabs-lockup.svg">
    <img class="mx-auto" alt="Xylolabs" src="https://huggingface.co/kernels/Xylolabs/onnx-pack-Mobilint-ARIES/resolve/main/assets/xylolabs-lockup.svg" width="256" height="40">
  </picture>
  <h1>onnx-pack-Mobilint-ARIES</h1>
</div>

Compile a multi-input ONNX graph into an MXQ pack for Mobilint ARIES. [aries-open-compiler](https://github.com/XylolabsInc/aries-open-compiler) lowers supported dense layers to MXQ and stores the other supported operators in a host graph plan.

## Usage

```python
import torch
from kernels import get_kernel

repo = "Xylolabs/onnx-pack-Mobilint-ARIES"
op = get_kernel(repo, version=1, backend="cpu", trust_remote_code=[repo])
pack = op.compile_onnx_pack("model.onnx", bits=8, mode="global8")
metadata = op.validate_pack(pack)
outputs = op.run(pack, [torch.randn(1, 64), torch.randn(1, 64)], backend="cpu-sim")
```

The example assumes two float32 inputs of shape `[1, 64]`. Pass input tensors in ONNX graph order. `inspect` reads the archive manifest and `validate_pack` verifies its sizes and content digests. Dense Conv2d and Gemm use the accelerator path in device mode.

Install `torch` and `numpy` alongside `kernels`. Put `mxcc` and `aries-rt` on `PATH` or set `MXCC_BIN` and `ARIES_RT_BIN`. Use `backend="device"` on a Linux host with `/dev/aries0`.

## License

Apache License 2.0. See `LICENSE.txt` and `NOTICE.txt` in the build.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
