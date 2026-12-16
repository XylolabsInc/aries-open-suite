# Validation Protocols and Published Results

Validation protocols, hang recovery classes, standard x86 host conditions, and published MLA100 results from `XylolabsInc/npu-benchmarks` (`docs/mobilint-mla100.md`, `data/mobilint-mla100.csv`).

## Benchmark Host and Accelerator Conditions

All published silicon measurements share this x86 host and card configuration:

| Component | Configuration |
| --- | --- |
| CPU | `AMD Ryzen 5 9600X (6C/12T)` |
| Platform / Chipset | `AMD B850` |
| System memory | `64 GB (2x32 GB) DDR5-5200` |
| Storage | `2 TB NVMe SSD (PCIe 5.0 x4, 32 GT/s)` |
| OS / Kernel | `Ubuntu 26.04.1 LTS (Linux 7.0.0-48-generic)` |
| IOMMU | Singleton IOMMU group in strict `DMA` mode |
| Accelerator & PCIe link | `Mobilint MLA100 (16 GB, PCIe 4.0 x8, 16 GT/s)` (`ARIES`, 2 clusters / 8 local + 2 global cores, 16 GiB LPDDR4X across 4 x 4 GiB banks, `1,250 MHz` NPU / `1,000 MHz` NoC active clocks) |
| Firmware | `1.2.8` (driver ABI and telemetry support `fw 1.2.4+`, including `1.2.5` and `1.2.8`; only published `fw 1.2.8` rows are listed below) |
| Open stack revisions | `aries-open-driver 1.15.0` (`a1bfa28`), `aries-open-runtime` (`215992d` / `a02fa81` / `b02fc84` / `5f6424e`), `aries-open-compiler` (`b92a448` / `mxcc v4` / `2e61b0a6`) |
| Official comparison stack | Public `qbruntime 1.6.0` on the same physical card and firmware `1.2.8` |

## Validation Protocols

### P3 Vision Parity and Throughput Protocol

Compares `aries-open-runtime` + `aries-open-driver` against official `qbruntime 1.6.0` on the same MLA100 card and same `.mxq` files under quiet-host conditions:

1. Bit-exact numerical parity: run identical preprocessed `224 x 224` ImageNet validation images (`200/200` subset in the published table; `bench/` also supports 5,000 ImageNet / 500 COCO) across `single`, `multi`, `global4`, and `global8`. Acceptance requires `200/200` exact agreement (`max_abs_diff = 0.0`) and identical Top-1.
2. Latency and throughput: measure 1-in-flight synchronous C ABI median latency (`bench/` via `libaries_open_rt`) and multi-worker aggregate throughput (`aries-rt bench` vs `qbruntime 1.6.0`), sampling `hwmon` power outside the timed loop.
3. Contract enforcement: `bench report` refuses ratios if PCI BDF, dataset identity, prepared-tensor SHA-256, contract hash, batch size, in-flight count, warm-up, or iteration count differ.

### 17-Probe Compiler Micro-Suite

`mxcc probe-suite` emits 17 minimal `.mxq` fixtures from `00_pure_halt` through DMA loopback (`01a..01d`), 64x64 INT8/W4 GEMM (`02a..04`), 256x256 multi-tile/loop GEMM (`05..07`), and full `skt/A.X-3.1-Light` shapes up to `10880 x 4096` and `4096 x 10880` (`08..11`):

- All 17 micro-probes passed bit-exact against host simulation on `fw 1.2.8` (`max_err = 0`, `cos = 1.000000`, `77.01 ms` total).
- All 14 real Layer-0 `skt/A.X-3.1-Light` projections (`q/k/v/o/gate/up/down` in W4A8 and W8A8) passed bit-exact against host simulation (`40.03 ms` W4A8, `73.17 ms` W8A8).

### Hang Classes and Recovery (`core_st` and PCI SBR)

| Hang Class | Signature | Recovery Path |
| --- | --- | --- |
| Missed completion IRQ | `NPU_DONE_TOGGLE` bit already flipped before `WAIT_DONE` timeout | `aries_core_wait_done()` recovers automatically via toggle poll |
| Soft core stall | Core stops responding in one run (`core_st` clears after soft reset) | `ARIES_IOC_UNLOCK_CORES` / FD close writes `STOP` (`0x02`), samples `CORE_DBG_DEP[0..11]` across `20 ms`, clears `CLUSTER_IRQ`, pulses soft-reset (`0x08 -> 0x00`) |
| Hard core wedging | `core_st` stays stuck across driver unload/reload | Unload `aries_open` and run PCI function reset or dedicated-bridge Secondary Bus Reset (`SBR`) (see `aries-open-driver/docs/troubleshooting.md`) |
| DMA quarantine (`dma_dead`) | Channel fails `dma_chan_stop()`, disabling bus mastering | Unbind/reload for `pci_reset_function_locked()`; if post-quarantine reset fails, cold power-cycle |

## Published Results (`fw 1.2.8`)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/mla100-runtime-comparison-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="../assets/mla100-runtime-comparison-light.png">
  <img alt="Mobilint MLA100 aries-open-runtime vs official qbruntime 1.6.0 comparison" src="../assets/mla100-runtime-comparison-light.png" width="100%">
</picture>

### Vision Classification Parity and Throughput (Open vs `qbruntime 1.6.0`)

224x224 INT8 ImageNet `.mxq` models on `fw 1.2.8`. Every model and core mode matched `200/200` images with `max_abs_diff = 0.0` and identical Top-1.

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

Batch-1 greedy runs on `aries-open-driver@a1bfa28`, `fw 1.2.8`, IOMMU `DMA`, zero vendor runtime libraries.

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

### `mxcc`-Compiled LLM (`skt/A.X-3.1-Light`, `aries-open-compiler`)

Full 32-layer `skt/A.X-3.1-Light` (7.26B, MHA 32/32) compiled from HF weights by `mxcc` v4 (`--mmap-imem`, AVX-512 host ops) across all 4 DDR banks on `/dev/aries0` (`aries-open-driver@a1bfa28`, `fw 1.2.8`, batch 1, greedy, MTP off). Quantized `.mxqpack` bundles are published at [Xylolabs/A.X-3.1-Light-Mobilint-MLA100](https://huggingface.co/Xylolabs/A.X-3.1-Light-Mobilint-MLA100).

| Quantization arm | Prompt | Resident DDR (MiB) | Load (s) | Decode (tokens/s) | Total / NPU / Host (ms/tok) | Output parity |
| --- | --- | ---: | ---: | ---: | --- | --- |
| W4A8 + W8 LM head, 4-core fused (`516` subgraphs) | KO / EN chat (16 out) | 3,497.31 | 3.51 | 14.70 / 14.69 | 68.05 / 66.93 / 1.12 (68.08 / 66.90 / 1.18) | Coherent KO/EN; bit-identical vs 2-core and 8-core fused |
| W4A8 + W8 LM head, 8-core fused (`1,032` subgraphs) | KO / EN chat (16 out) | 3,521.31 | 3.44 | 14.51 / 14.46 | 68.93 / 67.30 / 1.63 (69.18 / 67.44 / 1.74) | Coherent KO/EN; bit-identical vs 2-core and 4-core fused |
| W4A8 + W8 LM head, 2-core fused (`258` subgraphs) | KO / EN chat (16 out) | 3,489.31 | 4.05 | 14.08 / 14.07 | 71.00 / 69.86 / 1.14 (71.05 / 69.87 / 1.18) | Coherent KO/EN; bit-identical vs 4-core and 8-core fused |
| W8A8, 8-core fused (`1,032` subgraphs) | EN / KO chat (9 / 16 out) | 6,593.31 | 6.51 | 8.37 / 8.36 | 119.48 / 117.87 / 1.60 (119.60 / 117.94 / 1.67) | Clean EOS on EN chat (`Seoul.`); Layer-0 7/7 bit-exact |

### Phase-2.5 ISA Silicon Micro-Probes (`fw 1.2.8`)

29 targeted ISA micro-probes (`aries-open-compiler@2e61b0a6` on `aries-open-driver@a1bfa28`, `fw 1.2.8`, 29 s total window) completed `28/29` zero-hang executions and `17/29` exact/passing silicon matches (1 isolated fault on `p2_03h_mac_r63_a16_cand` with `r63 = 0x0001_0001`):

| Hardware block | Probe | Warm latency | Silicon outcome |
| --- | --- | ---: | --- |
| Native `W2xA8` MAC (`regs[6] = 0x8000`) | `p2_03g_mac_w2a8_256x128` | 53 us | `128/128` exact (`max_err = 0`), 2-pass K-accum, 2 OC tiles, Bank B1/B0 double-buffer |
| Fused inline 640 B `0xFF44` 4x16 PWL LUT | `p2_02_mac_lut_fl03` | 65 us | `cos = 0.999444`, `max_err = 1` (`48/64` exact, `64/64` exact with hardware round-half-up) |
| `MAC_EXEC` 3x3 Conv2D (`s=1, p=1`, W4) | `p2_04_mac_conv3x3_s1p1` | 52 us | `1,024/1,024` exact (`max_err = 0`) |
| `VEC_EXEC` MaxPool / 3x3 DWConv / AvgPool | `p2_08b` / `p2_09` / `p2_10` | 53 / 48 / 48 us | `256/256`, `256/256`, and `64/64` exact (`max_err = 0`) |
| `SFU_EXEC` 6-mode contract | `p2_13`..`p2_16c` | 46 to 79 us | `6/6` zero-hang; `fl = 0x12` ActSRAM zero-fill `64/64` exact (`46 us`); `0xe0 -> VEC 0x30 -> 0xe8` chain (`67 us`) |
| `Global4` 1-doorbell 4-core gang + `0x70` barrier | `p2_18_global4_4core_gang` | 54 us | `256/256` exact (`max_err = 0`) |

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
