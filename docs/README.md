# ARIES Open-Stack Engineering Documentation Index

Umbrella documentation index spanning all four public Mobilint ARIES (MLA100) repositories: `aries-open-suite`, `aries-open-driver`, `aries-open-runtime`, and `aries-open-compiler`.

## Topic Map Across All Four Repositories

| Topic | Canonical Document | Repository |
| --- | --- | --- |
| Hardware & software architecture | [architecture.md](architecture.md) | `aries-open-suite` |
| Validation protocols & published results | [validation-and-results.md](validation-and-results.md) | `aries-open-suite` |
| Reproducible vision benchmark harness | [../bench/README.md](../bench/README.md) | `aries-open-suite` |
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
| Clean-room LLM (`skt/A.X-3.1-Light`) & 17-probe suite | [llm-and-validation.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/llm-and-validation.md) | `aries-open-compiler` |

## Repository Indices, Licenses, and Provenance Boundaries

| Repository | License | Provenance | Index |
| --- | --- | --- | --- |
| `aries-open-driver` | `GPL-2.0-only` | Derived from Mobilint's public `aries-driver 1.15` Linux kernel module package (`GPL-2.0-only`) plus Xylolabs hardening, `FAST_ABI v1`, IOMMU/DMA safety, and Linux 5.15 to 7.0 compatibility changes | [Driver docs](https://github.com/XylolabsInc/aries-open-driver/blob/main/docs/README.md) · [ORIGINS.md](https://github.com/XylolabsInc/aries-open-driver/blob/main/ORIGINS.md) |
| `aries-open-runtime` | `Apache-2.0` | Original pure-Rust implementation; `aries-ioctl` implements the `/dev/aries*` ioctl ABI defined by public `mobilint-aries-driver` 1.15 plus `FAST_ABI v1` | [Runtime docs](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/README.md) · [ORIGINS.md](https://github.com/XylolabsInc/aries-open-runtime/blob/main/ORIGINS.md) |
| `aries-open-compiler` | `Apache-2.0` | Original pure-Rust implementation derived from public Hugging Face `.mxq`/`.onnx` artifacts, public GitHub repos, academic quantization papers, and black-box silicon micro-probes | [Compiler docs](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/README.md) · [ORIGINS.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/ORIGINS.md) |
| `aries-open-suite` | `Apache-2.0` | Umbrella workspace (`Makefile`, vision benchmark harness, and engineering docs); each submodule keeps its own license | [README.md](../README.md) |

## Provenance Attribution Convention

Every non-obvious technical fact across these four documentation trees carries an explicit provenance tag identifying how it is known:

- `public Mobilint docs`: published non-NDA user guides (`Mobilint MLA100 User Guide v3.1`) and online manuals (`https://docs.mobilint.com/`).
- `public HF .mxq inspection`: byte-level inspection of anonymously downloaded public `mobilint/*` Hugging Face `.mxq`, `.onnx`, `.safetensors`, and manifest artifacts.
- `black-box silicon probing`: empirical measurements and bit-exact micro-probe runs against physical MLA100 hardware through `aries-open-driver`.
- `repository source code`: direct implementation facts in `aries-open-{driver,runtime,compiler,suite}` and published benchmark tables in `XylolabsInc/npu-benchmarks`.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
