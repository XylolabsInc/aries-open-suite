# Validation Protocols and Published Results

Validation methodology, hang recovery classes, standard benchmark host conditions, and published MLA100 measurements reproduced from `XylolabsInc/npu-benchmarks` (`docs/mobilint-mla100.md`, `data/mobilint-mla100.csv`).

## Benchmark Host and Accelerator Conditions

All published silicon measurements below share the following x86 host and card setup (`source: XylolabsInc/npu-benchmarks docs/mobilint-mla100.md`):

| Component | Configuration |
| --- | --- |
| CPU | `AMD Ryzen 5 9600X (6C/12T)` |
| Platform / Chipset | `AMD B850` |
| System memory | `64 GB (2x32 GB) DDR5-5200` |
| Storage | `2 TB NVMe SSD (PCIe 5.0 x4, 32 GT/s)` |
| OS / Kernel | `Ubuntu 26.04.1 LTS (Linux 7.0.0-48-generic)` |
| IOMMU | Singleton IOMMU group in strict `DMA` mode |
| Accelerator & PCIe link | Mobilint MLA100 (`ARIES`, 2 clusters / 8 local + 2 global cores, 16 GiB LPDDR4X across 4 x 4 GiB banks, `1,250 MHz` NPU / `1,000 MHz` NoC active clocks), `PCIe 4.0 x8 (16 GT/s)` |
| Firmware | `1.2.8` (driver ABI and telemetry support `fw 1.2.4+`, including `1.2.5` and `1.2.8`; `npu-benchmarks` tracks the current `fw 1.2.8` firmware, so only published `fw 1.2.8` rows are tabulated here) |
| Open stack revisions | `aries-open-driver 1.15.0` (`a1bfa28`), `aries-open-runtime` (`215992d` / `a02fa81` / `b02fc84`), `aries-open-compiler` (`b92a448`) |
| Official comparison stack | Public `qbruntime 1.6.0` on the same physical card and firmware `1.2.8` |

## Validation Protocols

### P3 Vision Parity and Throughput Protocol

The P3 comparison protocol compares `aries-open-runtime` on `aries-open-driver` against official `qbruntime 1.6.0` on the same MLA100 card and same public `.mxq` files under quiet-host conditions (`source: aries-open-suite bench/README.md; XylolabsInc/npu-benchmarks docs/mobilint-mla100.md`):

1. **Bit-exact numerical parity**: Run identical preprocessed `224 x 224` ImageNet validation images (`200/200` subset in the published parity table; `bench/` also supports a deterministic 5,000-image ImageNet subset and 500-image COCO subset) through both stacks across all four core modes (`single`, `multi`, `global4`, `global8`). Acceptance requires `200/200` exact agreement (`max_abs_diff = 0.0`) and identical Top-1 accuracy.
2. **Latency and throughput**: Measure both 1-in-flight synchronous C ABI median latency (`bench/` via `libaries_open_rt`) and multi-worker aggregate throughput (`aries-rt bench` vs `qbruntime 1.6.0`), recording card power from `hwmon` outside the timed inference loop.
3. **Provenance enforcement**: `bench report` refuses ratios if PCI BDF, dataset identity, prepared-tensor SHA-256, contract hash, batch size, in-flight count, warm-up, or iteration count differ between CSVs.

### 17-Probe Compiler Micro-Suite

`mxcc probe-suite` generates 17 minimal `.mxq` containers progressing from `00_pure_halt` through DMA loopback (`01a..01d`), 64x64 INT8/W4 GEMM (`02a..04`), 256x256 multi-tile/loop GEMM (`05..07`), and full `skt/A.X-3.1-Light` projection shapes up to `10880 x 4096` and `4096 x 10880` (`08..11`) (`source: aries-open-compiler crates/mxcc-target/src/probes.rs; XylolabsInc/npu-benchmarks docs/mobilint-mla100.md`):

- All 17 micro-probes passed bit-exact against host simulation on `fw 1.2.8` (`max_err = 0`, `cos = 1.000000`, `77.01 ms` total).
- All 14 real Layer-0 `skt/A.X-3.1-Light` weight projections (`q/k/v/o/gate/up/down` in W4A8 and W8A8) passed bit-exact against host simulation (`40.03 ms` W4A8, `73.17 ms` W8A8).

### Hang Classes and Recovery (`core_st` and PCI SBR)

| Hang Class | Signature | Recovery Path |
| --- | --- | --- |
| Missed completion IRQ | `NPU_DONE_TOGGLE` bit already flipped before `WAIT_DONE` timeout | `aries_core_wait_done()` recovers automatically via toggle poll |
| Soft core stall | Core stops responding during a single run (`core_st` clears after soft reset) | `ARIES_IOC_UNLOCK_CORES` / FD close issues `STOP` (`0x02`), samples `CORE_DBG_DEP[0..11]` across `20 ms`, clears `CLUSTER_IRQ`, and pulses soft-reset (`0x08 -> 0x00`) |
| Hard core wedging | `core_st` remains stuck across driver unload and reload | Unload `aries_open` and trigger PCI function reset or dedicated-bridge Secondary Bus Reset (`SBR`) (`source: aries-open-driver docs/troubleshooting.md`) |
| DMA quarantine (`dma_dead`) | Channel fails `dma_chan_stop()`, disabling bus mastering | Unbind/reload to run `pci_reset_function_locked()`; if post-quarantine reset fails, perform a cold power cycle |

## Published Results (`fw 1.2.8`)

### Vision Classification Parity and Throughput (Open vs `qbruntime 1.6.0`)

224x224 INT8 public ImageNet `.mxq` models on `fw 1.2.8`. Every model and core mode matched `200/200` ImageNet images with `max_abs_diff = 0.0` and identical Top-1 accuracy (`source: XylolabsInc/npu-benchmarks data/mobilint-mla100.csv`).

| Model | Mode | Open FPS (`aries-rt bench`) | Official FPS (`qbruntime 1.6.0`) | 1-in-flight C ABI (ms) | 200-image parity | Card power (W, official `fw 1.2.8`) |
| --- | --- | ---: | ---: | ---: | --- | ---: |
| `AlexNet` | `single` | 1,027.9 | 1,023.3 | 1.58 | 200/200 exact (`0.0`, Top-1 `52.5%`) | 25.55 |
| `AlexNet` | `multi` | 494.6 | 502.5 | 4.06 | 200/200 exact (`0.0`, Top-1 `52.5%`) | 23.09 |
| `AlexNet` | `global4` | 943.9 | 966.9 | 1.51 | 200/200 exact (`0.0`, Top-1 `52.5%`) | 24.93 |
| `AlexNet` | `global8` | 666.4 | 695.3 | 1.50 | 200/200 exact (`0.0`, Top-1 `52.5%`) | 22.48 |
| `EfficientNet_B0` | `single` | 4,232.6 | 4,290.7 | 1.23 | 200/200 exact (`0.0`, Top-1 `72.5%`) | 24.79 |
| `EfficientNet_B0` | `multi` | 1,066.2 | 1,082.4 | 1.63 | 200/200 exact (`0.0`, Top-1 `72.5%`) | 22.89 |
| `EfficientNet_B0` | `global4` | 1,857.5 | 1,941.8 | 0.97 | 200/200 exact (`0.0`, Top-1 `72.5%`) | 21.38 |
| `EfficientNet_B0` | `global8` | 1,031.0 | 1,094.5 | 0.97 | 200/200 exact (`0.0`, Top-1 `72.5%`) | 19.46 |
| `MobileNet_V2.tv2_in1k` | `single` | 9,397.9 | 10,253.9 | 0.63 | 200/200 exact (`0.0`, Top-1 `70.0%`) | 25.89 |
| `MobileNet_V2.tv2_in1k` | `multi` | 2,572.2 | 2,802.0 | 0.77 | 200/200 exact (`0.0`, Top-1 `70.0%`) | 23.08 |
| `MobileNet_V2.tv2_in1k` | `global4` | 4,685.0 | 5,461.0 | 0.41 | 200/200 exact (`0.0`, Top-1 `70.0%`) | 21.87 |
| `MobileNet_V2.tv2_in1k` | `global8` | 2,549.5 | 3,059.8 | 0.40 | 200/200 exact (`0.0`, Top-1 `70.0%`) | 19.73 |
| `ResNet50.tv1_in1k` | `single` | 1,983.4 | 1,990.5 | 1.62 | 200/200 exact (`0.0`, Top-1 `73.5%`) | 27.65 |
| `ResNet50.tv1_in1k` | `multi` | 734.7 | 750.1 | 2.65 | 200/200 exact (`0.0`, Top-1 `73.5%`) | 25.63 |
| `ResNet50.tv1_in1k` | `global4` | 1,319.7 | 1,389.3 | 1.28 | 200/200 exact (`0.0`, Top-1 `73.5%`) | 25.15 |
| `ResNet50.tv1_in1k` | `global8` | 839.2 | 889.4 | 1.19 | 200/200 exact (`0.0`, Top-1 `73.5%`) | 22.04 |

### Pure-Rust LLMs and E2E VLM (`aries-open-runtime` on Public `mobilint/*` MXQv8 Bundles)

Batch-1 greedy runs on `aries-open-driver@a1bfa28`, `fw 1.2.8`, IOMMU `DMA`, with zero vendor runtime libraries (`source: XylolabsInc/npu-benchmarks data/mobilint-mla100.csv`).

| Model | Mode | Resident DDR (MiB) | Vision / Prefill (ms) | TTFT (ms) | Decode (tokens/s) | Notes |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `mobilint/Qwen2.5-0.5B-Instruct-aries-rb` | `global8` | 1,628.0 | 10.34 | 10.43 | 136.77 | 5 in / 24 out EN (`136.99` tokens/s KO); deterministic KV replay |
| `mobilint/Qwen2.5-0.5B-Instruct-aries-rb` | `global4` | 1,675.9 | 8.16 | 8.25 | 130.02 | 2 in / 3 out EN |
| `mobilint/Qwen2.5-0.5B-Instruct-aries-rb` | `single` | 489.1 | 11.68 | 11.77 | 119.63 | 2 in / 2 out EN |
| `mobilint/Qwen3-0.6B-aries-rb` | `global8` | 2,720.4 | 18.64 | 18.74 | 70.21 | 5 in / 24 out EN |
| `mobilint/Llama-3.2-1B-Instruct-aries-rb` | `global8` | 3,420.4 | 17.70 | 17.79 | 71.44 | 6 in / 24 out EN |
| `mobilint/Qwen3-1.7B-aries-rb` | `global8` | 3,516.7 | 26.79 | 26.90 | 47.38 | 5 in / 24 out EN |
| `mobilint/Llama-3.1-8B-Instruct-aries-rb` | `global8` | 7,550.8 | 87.24 | 87.34 | 13.94 | 6 in / 24 out EN; spans DDR Banks 0 and 1 |
| `mobilint/Qwen3-VL-2B-Instruct` (E2E VLM) | `global8` | - | 132.87 / 216.22 | 354.68 | 21.68 | 234 merged vision tokens + 3 DeepStack streams + 3-D M-RoPE, 24 out |

### Clean-Room Compiled LLM (`skt/A.X-3.1-Light`, `aries-open-compiler`)

Full 32-layer `skt/A.X-3.1-Light` (7.26B, MHA 32/32) compiled from Hugging Face weights by `mxcc` (`b92a448`) into 225 resident subgraphs spanning all 4 DDR banks and executed on `/dev/aries0` (`aries-open-driver@a1bfa28`, `fw 1.2.8`, batch 1, greedy, MTP off) (`source: XylolabsInc/npu-benchmarks data/mobilint-mla100.csv`).

| Quantization arm | Prompt | Resident DDR (MiB) | Load (s) | Decode (tokens/s) | Total / NPU / Host (ms/tok) | Bit-exact / Output check |
| --- | --- | ---: | ---: | ---: | --- | --- |
| W4A8 + W8 LM head (`ax31_light_w4a8_lm8.mxqpack`) | EN (7 in / 16 out) | 3,482.94 | 4.53 | 9.01 | 111.03 / 108.14 / 2.88 | Layer-0 7/7 projections bit-exact (`max_err = 0`, `cos = 1.000000`) |
| W4A8 + W8 LM head (`ax31_light_w4a8_lm8.mxqpack`) | KO chat (11 in / 16 out) | 3,482.94 | 3.92 | 8.80 | 113.65 / 110.06 / 3.59 | Layer-0 7/7 projections bit-exact (`max_err = 0`, `cos = 1.000000`) |
| W8A8 (`ax31_light_w8a8.mxqpack`) | EN (7 in / 16 out) | 6,546.94 | 9.30 | 6.56 | 152.37 / 149.42 / 2.95 | Answers `Seoul.` on capital prompt; Layer-0 7/7 bit-exact (`max_err = 0`) |
| W8A8 (`ax31_light_w8a8.mxqpack`) | KO chat (11 in / 16 out) | 6,546.94 | 8.57 | 6.54 | 152.97 / 149.46 / 3.51 | Layer-0 7/7 projections bit-exact (`max_err = 0`, `cos = 1.000000`) |

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
