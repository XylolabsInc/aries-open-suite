<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# Mobilint ARIES (MLA100) hardware and software architecture

System specs, on-chip SRAM tiers, and software stack boundaries for Mobilint MLA100 (ARIES). For full register layouts, ISA notes, and measured hardware limits, see [hardware-architecture.md](hardware-architecture.md).

## Hardware specifications (MLA100 PCIe card)

| Subsystem | Specification |
| --- | --- |
| Accelerator | Mobilint ARIES (`aries-rb`, PCI ID `0x209F:0x0000`), a Mobilint NPU on SEMIFIVE's 14 nm AI Inference SoC Platform, Samsung Foundry 14 nm ([lineage and sources](hardware-architecture.md#soc-lineage-and-ip)) |
| Compute clusters and cores | 2 clusters: 8 local compute cores (`4` per cluster, `hw_id = 0..3`) + 2 global coordinator cores (`1` per cluster, `hw_id = 8`) |
| Peak compute | `80 TOPS` (INT8) |
| Active clocks (register reading) | `1,250 MHz` NPU, `1,000 MHz` NoC read live from `CLOCK_NPU`/`CLOCK_NOC` registers while active (clock-gated with zero active FDs/VMAs). The NPU figure is the published 1.25 GHz NPU frequency, and Mobilint's Linux driver 1.15 names 1,250 MHz NPU and 1,000 MHz NoC as the firmware defaults |
| On-card memory | `16 GiB` LPDDR4X on our card (MLA100 is offered with 16 or 32 GB) (`4 x 4 GiB` banks from `0x8_0000_0000`; driver allocator supports up to `32 GiB` / `8` banks, while `aries-open-runtime` caps at 4 banks / `16 GiB`, so 32 GiB cards are not supported end to end) |
| Memory bandwidth | `66.7` GB/s (LPDDR4X) |
| Host interface | PCIe `4.0 x8` (`16 GT/s`), 4 PLDA scatter-gather DMA channels (`ch0/ch2` TX, `ch1/ch3` RX) |
| On-card firmware | Reported via `FW_VERSION` / `FW_CRC` registers (e.g., `1.2.5`, `1.2.8`) |
| Thermal design power | `25 W` TDP (active fan, PMIC rail telemetry via `hwmon`) |

## Memory hierarchy and on-chip SRAM tiers

| Tier | Address space | Window / compiler chunking | Access path |
| --- | --- | --- | --- |
| Local core Activation SRAM | `0x0000_0000 .. 0x005F_FFFF` (`SRAM_ACT_0A..2B`, slot `2B` starts at `0x0050_0000`) | 6 bank slots (`0A/1A/2A`, `0B/1B/2B`) at `1 MiB` spacing (`128 KiB` physical slot cap enforced by batched compiler) | Core DMA units `0` / `5`, MAC, VEC, SFU |
| Local core IMEM | `0x0080_0000` (local), `0x0880_0000` (global); BAR4 `0x1_0080_0000` .. `0x1_1880_0000` | `0xFF14` bootstrap and loaded `0xFF40` program (`0x0081_FFC0` completion doorbell) | Host DMA / BAR4 WC write; core `u=1` bootstrap DMA |
| Local core Param SRAM | `0x0090_0000` (`SRAM_PARAM_BASE`) | Compiler chunk size up to `64 KiB` (`128` OC-tiles x `512 B` of `0xFF44` post-MAC stripes); hardware SRAM capacity is unpublished | Core `u=1` DMA from DDR |
| Local core LUT SRAM | `0x00A0_0000` (`SRAM_LUT_BASE`) | `0xFF48` 256-entry activation lookup tables, depthwise records, and VEC/SFU coefficient records | Core `u=1` DMA from DDR |
| Local core Weight SRAM | `0x00B0_0000` (`B0`), `0x00B2_0000` (`B1`) | `128 KiB` spacing; compiler chunks up to `32` K-tiles (`64 KiB` W4 / `128 KiB` INT8) ping-ponged across `B0`/`B1` (capacity unpublished) | Core `u=1` DMA from DDR -> `64 x 64` weight tiles feeding MAC engines 0/1 |
| Per-core RMI SRAM | BAR4 `0x1_00C0_0000` .. `0x1_18C0_0000` | Dynamic runtime parameter registers (`in_delta`, `out_delta`, `seq_len`, `cache_end`) | Host BAR4 WC write / `reg_write32` |
| Cluster L2 SRAM | `0x1_0900_0000 .. 0x1_0A00_0000` (cl0), `0x1_1900_0000 .. 0x1_1A00_0000` (cl1) | `16 MiB` per cluster (address window; Mobilint gives 16 MiB of shared SPM per cluster) | Host DMA rejected with `-EINVAL`; 4-byte BAR read/write (`aries_pci_bar_rw`) and BAR4 `mmap` reach it |
| On-card LPDDR4X | `0x8_0000_0000 .. 0xB_FFFF_FFFF` (16 GiB MLA100) | `4 x 4 GiB` banks for `.mxq` weights, params, instruction streams, I/O tensors, and `@CAD` KV caches | Host PLDA SG-DMA (`<= 64 MiB` runtime chunks) and core `u=0/1/5` DMA |

## Open software stack

```text
+-----------------------------------------------------------------------------+
| Applications / CLI / Benchmarks                                             |
|  - aries-rt CLI (info, inspect, run, llm, vlm, asr, pack-llm, bench, ...)   |
|  - mxcc CLI (compile, compile-llm, compile-gemma4-mm, inspect, sim, ...)    |
|  - aries-open-suite bench/ (Python vision parity & latency harness)         |
|  - C/C++ callers via libaries_open_rt (aries_open_rt.h)                     |
+--------------------------------------+--------------------------------------+
                                       |
               +-----------------------+-----------------------+
               v                                               v
+-------------------------------+               +-----------------------------+
| aries-open-runtime (Apache-2) |               | aries-open-compiler (Ap-2)  |
|  - aries-mxq (.mxq v7/v8)     |   .mxq /      |  - mxcc-onnx & mxcc-ir      |
|  - aries-ext (MXQP v1/v2)     |   .mxqpack    |  - mxcc-quant & mxcc-calib  |
|  - aries-rt (engine, scheduler|<--------------|  - mxcc-isa (64-bit codec)   |
|    ImemTracker, LLM/VLM/ASR)  |               |  - mxcc-target (GEMM/probes)|
|  - aries-prof (Perfetto)      |               |  - mxcc-sim (AriesVm)       |
|  - aries-ioctl (chunked DMA)  |               |  - mxcc-emit (ONNX/LLM/MM)  |
+---------------+---------------+               +-----------------------------+
                |  /dev/aries<N> ioctls (standard + FAST_ABI v1), mmap, pread/pwrite
                v
+-----------------------------------------------------------------------------+
| aries-open-driver (GPL-2.0-only, derived from Mobilint aries-driver 1.15)   |
|  - aries_pci.c / aries_main.c: PCIe lifecycle, BAR0/2/4, MSI-X, AER, reset  |
|  - aries_dma.c: PLDA 4-ch SG-DMA, <=64KiB poll, pin caps, quarantine        |
|  - aries_mm.c: 4x4GiB DDR dual-RB allocator, per-FD crash teardown          |
|  - aries_core.c: 2x5 core FIFO locks, CQ/batch submit, core_st diagnostics  |
|  - aries_hwmon.c: Linux hwmon sensors (temp/V/I/W/PWM) + sysfs tree         |
+--------------------------------------+--------------------------------------+
                                       |  PCIe 4.0 x8 (16 GT/s), IOMMU DMA
                                       v
+-----------------------------------------------------------------------------+
| Mobilint MLA100 (ARIES) Card                                                |
|  Cluster 0: Global Core (hw8) + Local Cores 0..3 + L2 SRAM                  |
|  Cluster 1: Global Core (hw8) + Local Cores 0..3 + L2 SRAM                  |
|  16 GiB LPDDR4X (4 x 4 GiB banks) + On-Card Firmware (1.2.5 / 1.2.8)        |
+-----------------------------------------------------------------------------+
```

## Component documentation

- Driver memory map, DMA safety, and device ABI: [aries-open-driver/docs/README.md](https://github.com/XylolabsInc/aries-open-driver/blob/main/docs/README.md)
- Runtime core modes, `ImemTracker`, tensor I/O, profiler, and LLM/VLM/ASR: [aries-open-runtime/docs/README.md](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/README.md)
- Container format, 64-bit ISA, simulator, quantization, and compiler validation: [aries-open-compiler/docs/README.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/README.md)

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
