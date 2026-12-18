# Validation protocols and published results

Validation protocols, hang recovery classes, standard x86 host conditions, and published MLA100 results from `XylolabsInc/npu-benchmarks` (`docs/mobilint-mla100.md`, `data/mobilint-mla100.csv`).

## Benchmark host and accelerator conditions

All published silicon measurements share this x86 host and card configuration:

| Component | Configuration |
| --- | --- |
| CPU | `AMD Ryzen 5 9600X (6C/12T)` |
| Platform / Chipset | `AMD B850` |
| System memory | `64 GB (2x32 GB) DDR5-5200` |
| Storage | `2 TB NVMe SSD (PCIe 5.0 x4, 32 GT/s)` |
| OS / Kernel | `Ubuntu 26.04.1 LTS (Linux 7.0.0-48-generic)` |
| IOMMU | Singleton IOMMU group in strict `DMA` mode |
| Accelerator & PCIe link | `Mobilint MLA100 (16 GB, PCIe 4.0 x8, 16 GT/s)` (`ARIES`, 2 clusters / 8 local + 2 global cores, 16 GiB LPDDR4X across 4 x 4 GiB banks, `1,250 MHz` NPU / `1,000 MHz` NoC active clock register readings) |
| Firmware | `1.2.8` (driver ABI and telemetry support `fw 1.2.4+`, including `1.2.5` and `1.2.8`; only published `fw 1.2.8` rows are listed below) |
| Open stack revisions | `aries-open-driver 1.15.0` (`a1bfa28`), `aries-open-runtime` (`215992d` / `514ed02` / `5f6424e`), `aries-open-compiler` (`mxcc` v4; 1-core W8A8 row `b92a448`) |
| Official comparison stack | Public `qbruntime 1.6.0` on the same physical card and firmware `1.2.8` |

## Validation protocols

### P3 vision parity and throughput protocol

Compares `aries-open-runtime` + `aries-open-driver` against official `qbruntime 1.6.0` on the same MLA100 card and same `.mxq` files under quiet-host conditions:

1. Bit-exact numerical parity: run identical preprocessed `224 x 224` ImageNet validation images (`200/200` subset in the published table; `bench/` also supports 5,000 ImageNet / 500 COCO) across `single`, `multi`, `global4`, and `global8`. Acceptance requires `200/200` exact agreement (`max_abs_diff = 0.0`) and identical Top-1.
2. Latency and throughput: measure 1-in-flight synchronous C ABI median latency (`bench/` via `libaries_open_rt`) and multi-worker aggregate throughput (`aries-rt bench` vs `qbruntime 1.6.0`), sampling `hwmon` power outside the timed loop.
3. Contract enforcement: `bench report` refuses ratios if PCI BDF, dataset identity, prepared-tensor SHA-256, contract hash, batch size, in-flight count, warm-up, or iteration count differ.

### 17-Probe compiler micro-suite

`mxcc probe-suite` emits 17 minimal `.mxq` fixtures from `00_pure_halt` through DMA loopback (`01a..01d`), 64x64 INT8/W4 GEMM (`02a..04`), 256x256 multi-tile/loop GEMM (`05..07`), and full `skt/A.X-3.1-Light` shapes up to `10880 x 4096` and `4096 x 10880` (`08..11`):

- All 17 micro-probes passed bit-exact against host simulation on `fw 1.2.8` (`max_err = 0`, `cos = 1.000000`, `77.01 ms` total end-to-end suite wall time including model setup, DMA upload, and dispatch).
- All 14 real Layer-0 `skt/A.X-3.1-Light` projections (`q/k/v/o/gate/up/down` in W4A8 and W8A8) passed bit-exact against host simulation (`40.03 ms` W4A8 and `73.17 ms` W8A8 end-to-end suite wall times including setup and DMA upload; per-projection NPU compute times in `aries-open-compiler/FORMAT.md` are `262..635 us` for W4 and `372..977 us` for W8).

### Hang classes and recovery (`core_st` and PCI SBR)

| Hang Class | Signature | Recovery Path |
| --- | --- | --- |
| Missed completion IRQ | `NPU_DONE_TOGGLE` bit already flipped before `WAIT_DONE` timeout | `aries_core_wait_done()` recovers automatically via toggle poll |
| Soft core stall | Core stops responding in one run (`core_st` clears after soft reset) | `ARIES_IOC_UNLOCK_CORES` / FD close writes `STOP` (`0x02`), samples `CORE_DBG_DEP[0..11]` across `20 ms`, clears `CLUSTER_IRQ`, pulses soft-reset (`0x08 -> 0x00`) |
| Hard core wedging | `core_st` stays stuck across driver unload/reload | Unload `aries_open` and run PCI function reset or dedicated-bridge Secondary Bus Reset (`SBR`) (see `aries-open-driver/docs/troubleshooting.md`) |
| DMA quarantine (`dma_dead`) | Channel fails `dma_chan_stop()`, disabling bus mastering | Unbind/reload for `pci_reset_function_locked()`; if post-quarantine reset fails, cold power-cycle |

## Published results (`fw 1.2.8`)

### Vision classification parity and throughput (Open vs `qbruntime 1.6.0`)

224x224 INT8 ImageNet `.mxq` models on `fw 1.2.8` (`aries-open-runtime@5f6424e` vs official `qbruntime 1.6.0`, `92.6%` to `100.4%` of official throughput). Every model and core mode matched `200/200` images with `max_abs_diff = 0.0` and identical Top-1. `multi` is a cluster batch-4 hardware mode; in the `multi` rows below, `aries-rt bench` submits one `[224, 224, 3]` image (`batch 1`) per call and reports completed calls/s (`iters / wall_s`, 1 image per call, not multiplied by 4), matching the `batch 1` call basis of `qbruntime 1.6.0` and the 200-image parity runs.

| Model | Mode | Open FPS (`aries-rt bench`) | Official FPS (`qbruntime 1.6.0`) | 1-in-flight C ABI (ms) | 200-image parity | Card power (W, official `fw 1.2.8`) |
| --- | --- | ---: | ---: | ---: | --- | ---: |
| `AlexNet` | `single` | 1,027.5 | 1,023.3 | 1.59 | 200/200 exact (`0.0`, Top-1 `52.5%`) | 25.55 |
| `AlexNet` | `multi` | 501.2 | 502.5 | 4.06 | 200/200 exact (`0.0`, Top-1 `52.5%`) | 23.09 |
| `AlexNet` | `global4` | 961.4 | 966.9 | 1.54 | 200/200 exact (`0.0`, Top-1 `52.5%`) | 24.93 |
| `AlexNet` | `global8` | 680.8 | 695.3 | 1.51 | 200/200 exact (`0.0`, Top-1 `52.5%`) | 22.48 |
| `EfficientNet_B0` | `single` | 4,230.7 | 4,290.7 | 1.23 | 200/200 exact (`0.0`, Top-1 `72.5%`) | 24.79 |
| `EfficientNet_B0` | `multi` | 1,077.5 | 1,082.4 | 1.64 | 200/200 exact (`0.0`, Top-1 `72.5%`) | 22.89 |
| `EfficientNet_B0` | `global4` | 1,902.9 | 1,941.8 | 0.97 | 200/200 exact (`0.0`, Top-1 `72.5%`) | 21.38 |
| `EfficientNet_B0` | `global8` | 1,063.9 | 1,094.5 | 0.98 | 200/200 exact (`0.0`, Top-1 `72.5%`) | 19.46 |
| `MobileNet_V2.tv2_in1k` | `single` | 9,834.1 | 10,253.9 | 0.63 | 200/200 exact (`0.0`, Top-1 `70.0%`) | 25.89 |
| `MobileNet_V2.tv2_in1k` | `multi` | 2,680.5 | 2,802.0 | 0.77 | 200/200 exact (`0.0`, Top-1 `70.0%`) | 23.08 |
| `MobileNet_V2.tv2_in1k` | `global4` | 5,103.8 | 5,461.0 | 0.41 | 200/200 exact (`0.0`, Top-1 `70.0%`) | 21.87 |
| `MobileNet_V2.tv2_in1k` | `global8` | 2,832.2 | 3,059.8 | 0.40 | 200/200 exact (`0.0`, Top-1 `70.0%`) | 19.73 |
| `ResNet50.tv1_in1k` | `single` | 1,976.2 | 1,990.5 | 1.61 | 200/200 exact (`0.0`, Top-1 `73.5%`) | 27.65 |
| `ResNet50.tv1_in1k` | `multi` | 742.1 | 750.1 | 2.66 | 200/200 exact (`0.0`, Top-1 `73.5%`) | 25.63 |
| `ResNet50.tv1_in1k` | `global4` | 1,356.9 | 1,389.3 | 1.28 | 200/200 exact (`0.0`, Top-1 `73.5%`) | 25.15 |
| `ResNet50.tv1_in1k` | `global8` | 862.0 | 889.4 | 1.19 | 200/200 exact (`0.0`, Top-1 `73.5%`) | 22.04 |

### Pure-Rust LLMs, VLMs, and ASR (`aries-open-runtime` on public `mobilint/*` MXQv8 bundles)

Batch-1 greedy runs on `aries-open-driver@a1bfa28`, `fw 1.2.8`, IOMMU `DMA`, zero vendor runtime libraries.

| Model | Mode | Resident DDR (MiB) | Encoder / Prefill (ms) | TTFT (ms) | Decode (tokens/s) | Notes |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `mobilint/Qwen2.5-0.5B-Instruct-aries-rb` | `global8` | 1,628.0 | 10.62 | 10.72 | 137.84 | 5 in / 24 out EN (`514ed02`); deterministic KV replay |
| `mobilint/Qwen2.5-0.5B-Instruct-aries-rb` | `global4` | 1,675.9 | 8.16 | 8.25 | 130.02 | 2 in / 3 out EN (`215992d`) |
| `mobilint/Qwen2.5-0.5B-Instruct-aries-rb` | `single` | 489.1 | 11.68 | 11.77 | 119.63 | 2 in / 2 out EN (`215992d`) |
| `mobilint/Qwen3-0.6B-aries-rb` | `global8` | 2,720.4 | 19.11 | 19.21 | 70.20 | 5 in / 24 out EN (`514ed02`) |
| `mobilint/Llama-3.2-1B-Instruct-aries-rb` | `global8` | 3,420.4 | 17.97 | 18.06 | 72.18 | 6 in / 24 out EN (`514ed02`) |
| `mobilint/Qwen3-1.7B-aries-rb` | `global8` | 3,516.7 | 26.48 | 26.59 | 47.48 | 5 in / 24 out EN (`514ed02`) |
| `mobilint/Llama-3.1-8B-Instruct-aries-rb` | `global8` | 7,550.8 | 87.72 | 87.83 | 13.92 | 6 in / 24 out EN (`514ed02`); spans DDR Banks 0 and 1 |
| `mobilint/Qwen2-VL-2B-Instruct` (E2E VLM) | `global8` | - | 99.81 / 90.16 | 189.97 | 18.62 | 64 vision tokens, IEEE-754 FP16 (`0x8003`) + 10-core RMI (`514ed02`) |
| `mobilint/Qwen3-VL-2B-Instruct` (E2E VLM) | `global8` | - | 128.87 / 204.57 | 339.54 | 21.74 | 234 merged vision tokens + 3 DeepStack streams + 3-D M-RoPE (`514ed02`) |
| `mobilint/Qwen3-ASR-1.7B` (E2E ASR, EN 1.97 s) | `global8` | - | 33.14 / 69.15 | 69.16 | 17.46 | Exact EN transcript, 2 chunks / 26 audio tokens (`5f6424e`) |
| `mobilint/Qwen3-ASR-1.7B` (E2E ASR, KO 3.06 s) | `global8` | - | 62.48 / 92.71 | 92.71 | 17.45 | Exact KO transcript, 4 chunks / 40 audio tokens (`5f6424e`) |

### `mxcc`-compiled LLM (`skt/A.X-3.1-Light`, `aries-open-compiler`)

Full 32-layer `skt/A.X-3.1-Light` (7.26B, MHA 32/32) compiled from HF weights by `mxcc` (`mxcc` v4; 1-core W8A8 row `b92a448`) across all 4 DDR banks in 1-core per-projection (`225` subgraphs) and vertically fused 2/4/8-core (`258` / `516` / `1,032` subgraphs) builds on `/dev/aries0` (`aries-open-driver@a1bfa28`, `fw 1.2.8`, AVX-512 host ops on fused builds, batch 1, greedy, MTP off).

| Quantization arm | Prompt | Resident DDR (MiB) | Load (s) | Decode (tokens/s) | Total / NPU / Host (ms/tok) | Bit-exact / Output check |
| --- | --- | ---: | ---: | ---: | --- | --- |
| W4A8 + W8 head, 4-core fused + `--mmap-imem` (`516` subgraphs) | KO / EN chat (16 out) | 3,497.31 | 3.51 | 14.70 / 14.69 | 68.05 / 66.93 / 1.12 (68.08 / 66.90 / 1.18) | Coherent KO/EN; bit-identical vs 2-core and 8-core fused |
| W4A8 + W8 head, 8-core fused + `--mmap-imem` (`1,032` subgraphs) | KO / EN chat (16 out) | 3,521.31 | 3.44 | 14.51 / 14.46 | 68.93 / 67.30 / 1.63 (69.18 / 67.44 / 1.74) | Coherent KO/EN; bit-identical vs 2-core and 4-core fused |
| W4A8 + W8 head, 2-core fused + `--mmap-imem` (`258` subgraphs) | KO / EN chat (16 out) | 3,489.31 | 4.05 | 14.08 / 14.07 | 71.00 / 69.86 / 1.14 (71.05 / 69.87 / 1.18) | Coherent KO/EN; bit-identical vs 4-core and 8-core fused |
| W4A8 + W8 head, 1-core `--parallel-qkv` (`225` subgraphs) | EN / KO chat (16 out) | 3,483.25 | 4.28 | 11.87 / 11.84 | 84.27 / 81.66 / 2.61 (84.47 / 81.73 / 2.74) | Layer-0 7/7 projections bit-exact (`max_err = 0`, `cos = 1.000000`) |
| W8A8, 8-core fused + `--mmap-imem` (`1,032` subgraphs) | EN / KO chat (9 / 16 out) | 6,593.31 | 6.51 | 8.37 / 8.36 | 119.48 / 117.87 / 1.60 (119.60 / 117.94 / 1.67) | Clean EOS on EN chat (`Seoul.`); Layer-0 7/7 bit-exact |
| W8A8, 1-core (`225` subgraphs, `b92a448`) | EN / KO (16 out) | 6,546.94 | 9.30 (`8.57` KO) | 6.56 / 6.54 | 152.37 / 149.42 / 2.95 (152.97 / 149.46 / 3.51) | Answers `Seoul.` on capital prompt; Layer-0 7/7 bit-exact |

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
