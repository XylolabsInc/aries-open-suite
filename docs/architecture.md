<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# ARIES open software stack

```text
  ONNX model or LLM checkpoint
              |
              v
  aries-open-compiler (mxcc)          quantize, compile, simulate
              |
              |  .mxq or .mxqpack
              v
  aries-open-runtime                  aries-rt CLI, libaries_open_rt C library
              |
              |  /dev/aries<N>
              v
  aries-open-driver (aries_open.ko)   card memory, DMA, core locks, sensors
              |
              |  PCIe 4.0 x8
              v
  Mobilint MLA100 (ARIES)
```

| Part | Repository docs |
| --- | --- |
| Compiler | Quantization, simulator and file formats: [aries-open-compiler/docs](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/README.md) |
| Runtime | Core modes, tensor I/O, LLM, VLM and ASR models, profiler: [aries-open-runtime/docs](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/README.md) |
| Driver | Device interface, DMA, sensors, recovery: [aries-open-driver/docs](https://github.com/XylolabsInc/aries-open-driver/blob/main/docs/README.md) |

`aries-rt pack-onnx --cpu-sim` and `mxcc sim` run without a card. The chip is described in the [ARIES wiki](wiki/README.md).

## Several devices

The driver creates one `/dev/aries<N>` per ARIES chip, and `aries-rt --device` picks one. A model runs on one chip; the runtime does not split it over several. The four chips of an MLA400 have 16 GB each. The stack has been run only on the single-chip MLA100.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
