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

# aries-onnx-pack

Multi-input ONNX-to-`.mxqpack` (`onnx_pack_v1`) compiler, bundle inspector, and runner for Mobilint ARIES (MLA100),
wrapping `mxcc compile-onnx-pack` and `aries-rt pack-onnx` from
[aries-open-suite](https://github.com/XylolabsInc/aries-open-suite).

Dense `Conv2d` and `Linear`/`Gemm` layers lower to MLA100 `.mxq` subgraphs while depthwise convolutions, elementwise
ops, normalizations, and spatial ops run in the structured host graph plan.

## Requirements

- Python 3.10+, `torch`, and `numpy`.
- `mxcc` and `aries-rt` on `PATH`, in `~/.local/bin`, or pointed to by `MXCC_BIN` and `ARIES_RT_BIN`.
- Optional: `/dev/aries0` for hardware execution (otherwise use `backend="cpu-sim"` or `backend="mock"`).

## Usage

```sh
pip install kernels torch numpy
```

```python
import torch
from kernels import get_kernel

op = get_kernel("{{ repo_id }}", version={{ version }}, backend="cpu", trust_remote_code=["{{ repo_id }}"])
pack = op.compile_onnx_pack("model.onnx", bits=8, mode="global8")
meta = op.validate_pack(pack)
outputs = op.run(pack, [torch.randn(1, 64), torch.randn(1, 64)], backend="cpu-sim")
```

The Hub does not mark Xylolabs as a trusted kernel publisher, so `kernels` 0.19 and later require `trust_remote_code`
to name the repository as shown.

## API

| Function | Inputs | Output | Purpose |
| --- | --- | --- | --- |
| `compile_onnx_pack(onnx_path, output_path=None, *, calib=None, calib_samples=4, weights="mse", bits=8, mode="global8", max_m_chunk=512, min_npu_macs=0, out_headroom=1.35, a16_linear=False)` | ONNX path or bytes | `AriesOnnxPack` | Compile single- or multi-input ONNX into `.mxqpack` (`onnx_pack_v1`) |
| `run(pack, inputs=None, *, backend="cpu-sim", device="/dev/aries0", banks=4, timeout_ms=10000, no_mmap_imem=False, warmup=1, iters=1, return_metrics=False)` | `AriesOnnxPack` or path, optional tensor(s) | `list[Tensor]` (or `(outputs, metrics)`) | Execute `.mxqpack` via `aries-rt pack-onnx` on `/dev/aries0`, `--cpu-sim`, or `--mock` |
| `inspect(pack, *, verify=False)` | `AriesOnnxPack` or path | `dict` | Read MXQP header, manifest entries, and `onnx_pack_plan.json` presence |
| `validate_pack(pack)` | `AriesOnnxPack` or path | `dict` | Verify header, manifest, TOC, chunk, and entry CRC-32 + SHA-256 digests |

## Supported options

- `bits`: `8` or `4`; `weights`: `"mse"` or `"minmax"`; `mode`: `"single"`, `"global4"`, or `"global8"`.
- `backend`: `"device"` (`/dev/aries0`), `"cpu-sim"`, `"mock"`, or `"auto"`.

## License

Apache License 2.0 (`LICENSE.txt`, `NOTICE.txt`). Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
