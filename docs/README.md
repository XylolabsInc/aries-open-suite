<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# ARIES open-stack documentation

Cross-repository documentation index for `aries-open-suite`, `aries-open-driver`, `aries-open-runtime`, and `aries-open-compiler`.

## Topic map

| Topic | Document | Repository |
| --- | --- | --- |
| Software stack and memory hierarchy | [architecture.md](architecture.md) | `aries-open-suite` |
| ARIES hardware, address map, execution model, and measured limits | [hardware-architecture.md](hardware-architecture.md) | `aries-open-suite` |
| Validation protocols and published results | [validation-and-results.md](validation-and-results.md) | `aries-open-suite` |
| Vision benchmark harness and CLI reference | [../bench/README.md](../bench/README.md), [vision-benchmark.md](vision-benchmark.md) | `aries-open-suite` |
| Stack-wide troubleshooting | [troubleshooting.md](troubleshooting.md) | `aries-open-suite` |
| Glossary | [glossary.md](glossary.md) | `aries-open-suite` |
| Memory map, DDR banks, and DMA | [memory-map-and-dma.md](https://github.com/XylolabsInc/aries-open-driver/blob/main/docs/memory-map-and-dma.md) | `aries-open-driver` |
| Device interface (ioctls, sysfs, `hwmon`, udev) | [device-interface.md](https://github.com/XylolabsInc/aries-open-driver/blob/main/docs/device-interface.md) | `aries-open-driver` |
| Driver hang recovery and errno triage | [troubleshooting.md](https://github.com/XylolabsInc/aries-open-driver/blob/main/docs/troubleshooting.md) | `aries-open-driver` |
| Execution model, core modes, and `ImemTracker` | [execution-model.md](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/execution-model.md) | `aries-open-runtime` |
| `.mxq` loading, relocations, `0x0007`/`0x8003` I/O, and C ABI | [container-and-io.md](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/container-and-io.md) | `aries-open-runtime` |
| LLM, VLM (`Qwen2/3-VL`), and ASR (`Qwen3-ASR`) execution | [llm-vlm-asr.md](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/llm-vlm-asr.md) | `aries-open-runtime` |
| Host SIMD kernels, overlapped prefill, and multimodal sidecars | [fast-runtime-and-multimodal.md](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/fast-runtime-and-multimodal.md) | `aries-open-runtime` |
| Perfetto profiler and roofline analyzer (`aries-prof`) | [profiler.md](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/profiler.md) | `aries-open-runtime` |
| `.mxq` v7/v8 container and `.mxqpack` (`MXQP` v1/v2) format | [container-format.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/container-format.md), [FORMAT.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/FORMAT.md), [FORMAT_EXT.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/FORMAT_EXT.md) | `aries-open-compiler` |
| 64-bit ARIES ISA reference and open fields | [isa.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/isa.md) | `aries-open-compiler` |
| Functional simulator (`crates/mxcc-sim`) | [simulator.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/simulator.md) | `aries-open-compiler` |
| Quantization (INT8/INT4, A16/O16, Hadamard, SmoothQuant, GPTQ) | [quantization.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/quantization.md) | `aries-open-compiler` |
| LLM compilation and 17-probe micro-suite | [llm-and-validation.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/llm-and-validation.md) | `aries-open-compiler` |
| Gemma 4 compilation and multimodal sidecars | [gemma4.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/gemma4.md) | `aries-open-compiler` |

## Repositories and licenses

| Repository | License | Role | Index |
| --- | --- | --- | --- |
| `aries-open-driver` | `GPL-2.0-only` | Linux PCIe kernel module (`aries_open.ko`), `FAST_ABI v1`, IOMMU/DMA safety, `hwmon` telemetry, Linux 5.15 to 7.0 | [Driver docs](https://github.com/XylolabsInc/aries-open-driver/blob/main/docs/README.md) |
| `aries-open-runtime` | `Apache-2.0` | Pure-Rust `.mxq` v7/v8 and `.mxqpack` (`MXQP` v1/v2) runtime (`aries-rt`, `libaries_open_rt`, `aries-prof`, mock device) | [Runtime docs](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/README.md) |
| `aries-open-compiler` | `Apache-2.0` | Rust ONNX/LLM-to-MXQ compiler (`mxcc`), 64-bit ARIES ISA codec, INT8/INT4/A16 quantizers, host simulator | [Compiler docs](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/README.md) |
| `aries-open-suite` | `Apache-2.0` | Umbrella workspace (`Makefile`, vision benchmark harness, docs); submodules keep their own licenses | [README.md](../README.md) |

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
