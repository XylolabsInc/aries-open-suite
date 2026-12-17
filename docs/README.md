# ARIES Open-Stack Engineering Documentation Index

Umbrella docs index across all four Mobilint ARIES (MLA100) repos: `aries-open-suite`, `aries-open-driver`, `aries-open-runtime`, and `aries-open-compiler`.

## Topic Map Across All Four Repositories

| Topic | Canonical Document | Repository |
| --- | --- | --- |
| Hardware & software architecture | [architecture.md](architecture.md) | `aries-open-suite` |
| ARIES chip, address map, execution model, and measured limits | [hardware-architecture.md](hardware-architecture.md) | `aries-open-suite` |
| Validation protocols & published results | [validation-and-results.md](validation-and-results.md) | `aries-open-suite` |
| Reproducible vision benchmark harness | [../bench/README.md](../bench/README.md), [vision-benchmark.md](vision-benchmark.md) | `aries-open-suite` |
| Stack-wide troubleshooting | [troubleshooting.md](troubleshooting.md) | `aries-open-suite` |
| Technical glossary | [glossary.md](glossary.md) | `aries-open-suite` |
| Memory map, DDR banks, and DMA | [memory-map-and-dma.md](https://github.com/XylolabsInc/aries-open-driver/blob/main/docs/memory-map-and-dma.md) | `aries-open-driver` |
| Device interface (ioctls, sysfs, `hwmon`, udev) | [device-interface.md](https://github.com/XylolabsInc/aries-open-driver/blob/main/docs/device-interface.md) | `aries-open-driver` |
| Driver hang recovery & errno triage | [troubleshooting.md](https://github.com/XylolabsInc/aries-open-driver/blob/main/docs/troubleshooting.md) | `aries-open-driver` |
| Execution model, core modes, `ImemTracker` | [execution-model.md](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/execution-model.md) | `aries-open-runtime` |
| `.mxq` loading, relocations, `0x0007`/`0x8003` I/O, C ABI | [container-and-io.md](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/container-and-io.md) | `aries-open-runtime` |
| LLM, VLM (`Qwen2/3-VL`), and ASR (`Qwen3-ASR`) paths | [llm-vlm-asr.md](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/llm-vlm-asr.md) | `aries-open-runtime` |
| `.mxq` v7/v8 container & `.mxqpack` (`MXQP` v1) spec | [container-format.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/container-format.md) | `aries-open-compiler` |
| 64-bit ARIES ISA (decoded reference & open unknowns) | [isa.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/isa.md) | `aries-open-compiler` |
| Quantization (INT8/INT4, SmoothQuant, GPTQ, gaps) | [quantization.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/quantization.md) | `aries-open-compiler` |
| `mxcc` LLM (`skt/A.X-3.1-Light`) & 17-probe suite | [llm-and-validation.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/llm-and-validation.md) | `aries-open-compiler` |

## Repositories and Licenses

| Repository | License | Role | Index |
| --- | --- | --- | --- |
| `aries-open-driver` | `GPL-2.0-only` | Linux PCIe kernel module (`aries_open.ko`), `FAST_ABI v1`, IOMMU/DMA safety, `hwmon` telemetry, Linux 5.15 to 7.0 support | [Driver docs](https://github.com/XylolabsInc/aries-open-driver/blob/main/docs/README.md) |
| `aries-open-runtime` | `Apache-2.0` | Pure-Rust `.mxq` v7/v8 and `.mxqpack` runtime (`aries-rt` CLI, `libaries_open_rt` C ABI, mock device) | [Runtime docs](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/README.md) |
| `aries-open-compiler` | `Apache-2.0` | Rust ONNX-to-MXQ compiler (`mxcc`), 64-bit ARIES ISA codec, INT8/INT4 quantizers, host simulator | [Compiler docs](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/README.md) |
| `aries-open-suite` | `Apache-2.0` | Umbrella workspace (`Makefile`, vision benchmark harness, docs); submodules keep their own licenses | [README.md](../README.md) |

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
