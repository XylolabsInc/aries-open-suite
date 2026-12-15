# Mobilint ARIES (MLA100) Hardware and Software Architecture

Architectural reference for the Mobilint MLA100 (ARIES) accelerator and the four-repository open software stack.

## Hardware Specifications (MLA100 PCIe Card)

| Subsystem | Specification | Provenance |
| --- | --- | --- |
| Accelerator | Mobilint ARIES (`aries-rb`, PCI ID `0x209F:0x0000`) | Public Mobilint MLA100 User Guide v3.1; `aries-open-driver` `aries_open.h` |
| Compute clusters & cores | 2 clusters: 8 local compute cores (`4` per cluster, `hw_id = 0..3`) + 2 global coordinator cores (`1` per cluster, `hw_id = 8`) | Public Mobilint ARIES docs (`https://docs.mobilint.com/aries/en/latest/`); `aries-open-driver` `aries_open.h` |
| Peak compute | `80 TOPS` (INT8) | Public Mobilint MLA100 User Guide v3.1 |
| Active clocks | `1,250 MHz` NPU, `1,000 MHz` NoC (clock-gated when zero active FDs/VMAs) | Public Mobilint MLA100 User Guide v3.1; live telemetry via `aries-open-driver` |
| On-card memory | `16 GiB` LPDDR4X (`4 x 4 GiB` banks starting at `0x8_0000_0000`; architecture supports up to `32 GiB` across `8 x 4 GiB` banks) | Public Mobilint MLA100 User Guide v3.1; `aries-open-driver` `aries_mm.c` |
| Memory bandwidth | `66.7` GB/s (LPDDR4X) | Public Mobilint MLA100 User Guide v3.1 |
| Host interface | PCIe `4.0 x8` (`16 GT/s`), 4 PLDA scatter-gather DMA channels (`ch0/ch2` TX, `ch1/ch3` RX) | Public Mobilint MLA100 User Guide v3.1; `aries-open-driver` `aries_dma.c` |
| On-card storage & I/O | `32 MB` SPI flash (on-card firmware, e.g., `1.2.5`, `1.2.8`), 1x UART | Public Mobilint MLA100 User Guide v3.1 |
| Thermal design power | `25 W` TDP (active fan, PMIC rail telemetry via `hwmon`) | Public Mobilint MLA100 User Guide v3.1; `aries-open-driver` `aries_hwmon.c` |

## Memory Hierarchy and On-Chip SRAM Tiers

ARIES separates host-visible PCIe BAR windows, per-core local SRAM banks, cluster L2 SRAM, and off-chip LPDDR4X (`source: aries-open-driver aries_open.h; public HF .mxq inspection; black-box silicon probing via mxcc micro-probes`):

| Tier | Address Space | Capacity / Geometry | Access Path |
| --- | --- | --- | --- |
| Local core Activation SRAM | `0x0000_0000 .. 0x0050_0000` (`SRAM_ACT_0A..2B`) | 6 bank slots (`0A/1A/2A`, `0B/1B/2B`) for double-buffered activations and MAC outputs | Core DMA units `0` / `5`, MAC, VEC, SFU |
| Local core IMEM | `0x0080_0000` (local), `0x0880_0000` (global); BAR4 `0x1_0080_0000` .. `0x1_1880_0000` | Stores `0xFF14` bootstrap and loaded `0xFF40` program (`0x0081_FFC0` completion doorbell) | Host DMA / BAR4 WC write; core `u=1` bootstrap DMA |
| Local core Param SRAM | `0x0090_0000` (`SRAM_PARAM_BASE`) | `64 KiB` active chunk (`128` OC-tiles x `512 B` of `0xFF44` post-MAC stripes) | Core `u=1` DMA from DDR |
| Local core LUT SRAM | `0x00A0_0000` (`SRAM_LUT_BASE`) | `0xFF48` 256-entry activation lookup tables and depthwise parameter records | Core `u=1` DMA from DDR |
| Local core Weight SRAM | `0x00B0_0000` (`B0`), `0x00B2_0000` (`B1`) | Double-buffered `128 KiB` stride ping-pong banks (`<= 32` K-tiles = `64 KiB` W4 / `128 KiB` INT8 per super-chunk) | Core `u=1` DMA from DDR -> systolic `64 x 64` MAC array |
| Per-core RMI SRAM | BAR4 `0x1_00C0_0000` .. `0x1_18C0_0000` | Dynamic runtime parameter registers (`in_delta`, `out_delta`, `seq_len`, `cache_end`) | Host BAR4 WC write / `reg_write32` |
| Cluster L2 SRAM | `0x1_0900_0000 .. 0x1_0A00_0000` (cl0), `0x1_1900_0000 .. 0x1_1A00_0000` (cl1) | `16 MiB` address window per cluster | On-chip only (host DMA rejected with `-EINVAL`) |
| On-card LPDDR4X | `0x8_0000_0000 .. 0xB_FFFF_FFFF` (16 GiB MLA100) | `4 x 4 GiB` banks holding `.mxq` weights, params, instruction streams, I/O tensors, and `@CAD` KV caches | Host PLDA SG-DMA (`<= 64 MiB` runtime chunks) and core `u=0/1/5` DMA |

## Open Software Stack Architecture

```text
+-----------------------------------------------------------------------------+
| Applications / CLI / Benchmarks                                             |
|  - aries-rt CLI (info, inspect, run, llm, bench, selftest, bundle-run)      |
|  - mxcc CLI (compile, compile-llm, inspect, validate, sim, probe-suite)     |
|  - aries-open-suite bench/ (Python vision parity & latency harness)         |
|  - C/C++ callers via libaries_open_rt (aries_open_rt.h)                     |
+--------------------------------------+--------------------------------------+
                                       |
               +-----------------------+-----------------------+
               v                                               v
+-------------------------------+               +-----------------------------+
| aries-open-runtime (Apache-2) |               | aries-open-compiler (Ap-2)  |
|  - aries-mxq (.mxq v7/v8)     |   .mxq /      |  - mxcc-onnx & mxcc-ir      |
|  - aries-ext (.mxqpack/MoE)   |  .mxqpack     |  - mxcc-quant & mxcc-calib  |
|  - aries-rt (engine, scheduler|<--------------|  - mxcc-isa (64-bit codec)   |
|    ImemTracker, LLM/VLM/ASR)  |               |  - mxcc-target (GEMM/probes)|
|  - aries-ioctl (chunked DMA)  |               |  - mxcc-emit (host sim/LLM) |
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

## Detailed Component Guides

- Driver memory map, DMA safety, and device ABI: [aries-open-driver/docs/README.md](https://github.com/XylolabsInc/aries-open-driver/blob/main/docs/README.md)
- Runtime core modes, `ImemTracker`, tensor I/O, and LLM/VLM/ASR: [aries-open-runtime/docs/README.md](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/README.md)
- Container format, 64-bit ISA reference, quantization, and compiler validation: [aries-open-compiler/docs/README.md](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/README.md)

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
