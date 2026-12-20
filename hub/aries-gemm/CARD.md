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

# aries-gemm

INT8 and INT4 GEMM (`y = x @ W^T + b`) compiled to 64-bit Mobilint ARIES (MLA100) `.mxq` v7/v8 binaries via `mxcc`,
with static MLA100 ISA rules 1 to 5 checks (`mxcc validate`), host 64-bit ISA VM execution (`mxcc sim`), and hardware
or mock execution via `aries-rt` from [aries-open-suite](https://github.com/XylolabsInc/aries-open-suite).

A pure-Python ONNX `Gemm` protobuf emitter is bundled inside the package, so no `onnx` Python package is required.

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

aries_gemm = get_kernel("{{ repo_id }}", version={{ version }}, backend="cpu", trust_remote_code=["{{ repo_id }}"])
w = torch.randn(128, 64) * 0.1
b = torch.randn(128) * 0.05
calib = torch.randn(16, 64)

compiled = aries_gemm.prepare_weight(w, b, bits=8, quant="mse", mode="single", mxq_version=7, calib=calib)
report = aries_gemm.validate(compiled)
y = aries_gemm.linear(torch.randn(1, 64), compiled, backend="sim")
```

The Hub does not mark Xylolabs as a trusted kernel publisher, so `kernels` 0.19 and later require `trust_remote_code`
to name the repository as shown.

## API

| Function | Inputs | Output | Purpose |
| --- | --- | --- | --- |
| `emit_gemm_onnx(weight, bias=None, *, batch_size=1)` | float `[out, in]`, optional `[out]` | `bytes` | Pure-Python ONNX `Gemm(transB=1)` protobuf emitter |
| `prepare_weight(weight, bias=None, *, bits=8, quant="mse", mode="single", mxq_version=7, calib=None, ...)` | weight `[out, in]`, optional bias/calib | `AriesGemmWeight` | Compile to `.mxq` v7/v8 (`0xFF4C` W8/W4 packing, `0xFF44` planar post-MAC) |
| `validate(weight_or_path)` | `AriesGemmWeight` or path | `dict` | Run `mxcc validate` static container, relocation, and MLA100 ISA rules 1 to 5 |
| `linear(x, weight, *, backend="auto", device="/dev/aries0", mode="auto", engine="auto", mock=False)` | x `[..., in]`, `AriesGemmWeight` | float32 `[..., out]` | Run compiled `.mxq` via `mxcc sim` or `libaries_open_rt` |
| `run_device(weight_or_path, x=None, *, device="/dev/aries0", mock=False, mode=None, iters=1)` | `AriesGemmWeight` or path | `dict` | Run `aries-rt run --json` on `/dev/aries0` or `--mock` |
| `reference(x, weight)` | x `[..., in]`, `AriesGemmWeight` | float64 `[..., out]` | Exact float64 `x @ W^T + b` reference |

## Supported options

- `bits`: `8` (INT8) or `4` (INT4).
- `quant`: `"mse"`, `"minmax"`, `"gptq"`, or `"smoothquant"`.
- `mode`: `"single"`, `"multi"`, `"global4"`, `"global8"`, or `"all"`.
- `mxq_version`: `7` or `8`.

## License

Apache License 2.0 (`LICENSE.txt`, `NOTICE.txt`). Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
