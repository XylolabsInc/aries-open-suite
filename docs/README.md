<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# ARIES open-stack documentation

Installation and a first run are in the [suite README](../README.md).

## This repository

| Page | Contents |
| --- | --- |
| [wiki/README.md](wiki/README.md) | ARIES wiki: the chip, NPU core, number formats, performance |
| [architecture.md](architecture.md) | How the driver, runtime and compiler fit together |
| [mobilint-documents.md](mobilint-documents.md) | Mobilint's products, manuals, papers and public repositories |
| [troubleshooting.md](troubleshooting.md) | Common failures across the stack |
| [glossary.md](glossary.md) | Terms |
| [agent-quickstart.md](agent-quickstart.md) | Set-up with a coding agent |
| [../bench/README.md](../bench/README.md), [vision-benchmark.md](vision-benchmark.md) | Vision benchmark: quick start and reference |

## Driver

| Page | Contents |
| --- | --- |
| [device-interface.md](https://github.com/XylolabsInc/aries-open-driver/blob/main/docs/device-interface.md) | ioctls, sysfs, `hwmon` and udev |
| [memory-map-and-dma.md](https://github.com/XylolabsInc/aries-open-driver/blob/main/docs/memory-map-and-dma.md) | BAR windows, card memory and DMA |
| [troubleshooting.md](https://github.com/XylolabsInc/aries-open-driver/blob/main/docs/troubleshooting.md) | Core hangs, PCI reset and error codes |

## Runtime

| Page | Contents |
| --- | --- |
| [execution-model.md](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/execution-model.md) | Core modes and scheduling |
| [container-and-io.md](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/container-and-io.md) | `.mxq` loading, tensor I/O and the C API |
| [llm-vlm-asr.md](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/llm-vlm-asr.md) | Language, vision-language and speech models |
| [fast-runtime-and-multimodal.md](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/fast-runtime-and-multimodal.md) | Host SIMD kernels and multimodal sidecars |
| [profiler.md](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/profiler.md) | Perfetto traces and `profile-report` |

## Compiler

| Page | Contents |
| --- | --- |
| [quantization.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/quantization.md) | Weight and activation widths, quantizers and mixed precision |
| [gemma4.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/gemma4.md) | Gemma 4 decoders and multimodal sidecars |
| [llm-and-validation.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/llm-and-validation.md) | How `compile-llm` lowers a model |
| [simulator.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/simulator.md) | The NPU simulator and `mxcc sim` |
| [isa.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/isa.md) | Instructions `mxcc` emits |
| [container-format.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/container-format.md), [FORMAT.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/FORMAT.md), [FORMAT_EXT.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/FORMAT_EXT.md) | `.mxq` and `.mxqpack` formats |

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
