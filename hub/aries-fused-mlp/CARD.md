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

# aries-fused-mlp

Fused 2-layer MLP (`Gemm -> Relu -> Gemm`), `Conv + BatchNorm + Act`, and `SwiGLU` blocks compiled to 64-bit
Mobilint ARIES (MLA100) `.mxq` binaries via `mxcc` SSA fusion, with static ISA checks (`mxcc validate`),
host ISA VM execution (`mxcc sim`), and hardware or mock execution via `aries-rt` from
[aries-open-suite](https://github.com/XylolabsInc/aries-open-suite).

A pure-Python ONNX protobuf emitter is bundled inside the package, so no `onnx` Python package is required.

## Requirements

- Python 3.10+, `torch`, and `numpy`.
- `mxcc` on `PATH`, in `~/.local/bin/mxcc`, or pointed to by `MXCC_BIN` (installed via `aries-open-suite/scripts/install.sh`).
- Optional: `aries-rt` (`ARIES_RT_BIN` or `PATH`) and `/dev/aries0` for hardware execution.

## Usage

```sh
pip install kernels torch numpy
```

```python
import torch
from kernels import get_kernel

fused = get_kernel("{{ repo_id }}", version={{ version }}, backend="cpu", trust_remote_code=["{{ repo_id }}"])
w1 = torch.randn(128, 64) * 0.1
w2 = torch.randn(64, 128) * 0.1
calib = torch.randn(16, 64)

compiled = fused.prepare_mlp(w1, w2, bits=8, quant="mse", mode="single", calib=calib)
report = fused.validate(compiled)
y = fused.mlp(torch.randn(1, 64), compiled, backend="sim")
```

The Hub does not mark Xylolabs as a trusted kernel publisher, so `kernels` 0.19 and later require `trust_remote_code`
to name the repository as shown.

## API

| Function | Inputs | Output | Purpose |
| --- | --- | --- | --- |
| `prepare_mlp(w1, w2, b1=None, b2=None, *, activation="relu", bits=8, quant="mse", mode="single", mxq_version=7, calib=None)` | `w1 [H, D]`, `w2 [O, H]` | `AriesFusedMlp` | Emit `Gemm -> Act -> Gemm` ONNX and compile to `.mxq` via `mxcc` |
| `prepare_swiglu(w_gate, w_up, w_down, *, seq_len=1, bits=8, quant="mse", mode="single", mxq_version=7, calib=None)` | `w_gate/w_up [H, D]`, `w_down [D, H]` | `AriesFusedMlp` | Emit SwiGLU ONNX (`silu(x Wg^T) * (x Wu^T) @ Wd^T`) and compile to `.mxq` |
| `prepare_conv_bn_act(weight, bias=None, *, bn_scale=None, bn_bias=None, bn_mean=None, bn_var=None, activation="relu", input_hw=(8, 8), ...)` | `weight [OC, IC, KH, KW]` | `AriesFusedMlp` | Emit `Conv -> BatchNormalization -> Act` ONNX and fold/fuse in `mxcc` |
| `mlp(x, module, *, backend="auto", device="/dev/aries0", mode="auto", engine="auto", mock=False)` | `x`, `AriesFusedMlp` | float32 tensor | Execute compiled `.mxq` via `mxcc sim` or `libaries_open_rt` |
| `run_device(module_or_path, x=None, *, device="/dev/aries0", mock=False, mode=None, iters=1)` | `AriesFusedMlp` or path | `dict` | Run `aries-rt run --json` on `/dev/aries0` or `--mock` |
| `validate(module_or_path)` | `AriesFusedMlp` or path | `dict` | Run `mxcc validate` static container, relocation, and MLA100 ISA rules 1 to 5 |
| `reference(x, module)` | `x`, `AriesFusedMlp` | float64 tensor | Exact float64 reference for `mlp`, `swiglu`, or `conv_bn_act` |

## License

Apache License 2.0 (`LICENSE.txt`, `NOTICE.txt`). Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
