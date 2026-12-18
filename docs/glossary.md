<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# ARIES open-stack glossary

Terms used across `aries-open-suite`, `aries-open-driver`, `aries-open-runtime`, and `aries-open-compiler`.

| Term | Definition |
| --- | --- |
| `A16` / `O16` (`PL_HL_S8S8`) | 16-bit planar signed MAC activation/output format (`128 B` per 64-ch tile: `hi_s8[64]` then `lo_s8[64]`, `V = 256 * hi_s8 + lo_s8`). |
| `ARIES` (`aries-rb`) | Mobilint NPU on MLA100 (`target_arch = 3`): 2 clusters, 8 local + 2 global cores, 16 GiB LPDDR4X across 4 x 4 GiB banks. |
| `BAR0` / `BAR2` / `BAR4` | PCIe BARs: BAR0 = PLDA bridge/IRQ and 4 SG-DMA channels; BAR2 = `SYS_REG`/`NPU_REG` (UC); BAR4 = `512 MiB` internal IMEM/RMI/SRAM (WC). |
| `@BDY` | Top-level `.mxq` section holding compiled subgraph bundles (`@MTA`, `@CRE`, `@IPT`, `@OPT`, `@SQL`, `@BIN`, `@RMI`, `@CAD`, `@RLC` or `@INB`+`@IVG`). |
| `@BIN` | `.mxq` blob section storing `0xFF4C` weights, `0xFF44` post-MAC params, `0xFF48` LUTs/depthwise/coeff data, `0xFF40` instructions, and `0xFF14` bootstraps. |
| `BR_6b` | Conditional branch loop (`0x6B` `BLT`) in `mxcc` `compile_aries_gemm` iterating OC-tiles and K-chunks while keeping IMEM under `6 KiB`. |
| `@CAD` | `.mxq` cache descriptor section declaring on-card DDR KV-cache buffers (two per layer on inspected LLMs). |
| `CQ` | Command-queue core trigger (`ARIES_IOC_POST_INFER_CQ`): writes `0x80` to `CORE_CONTROL`, then `0x88, 0xC1, value, 0x00` to `CORE_CMD_IN`. |
| `core_st` | Per-core status register (`0x0_1030_0000 + cl*0x1000 + hc*0x100`) logged by `aries-open-driver` on `WAIT_DONE` timeouts. |
| `@CRE` | `.mxq` core-slot capability section listing supported `(core_id, cluster_id, mode_mask)` combinations. |
| `FAST_ABI v1` | Private ioctl extensions (`0x80..0x82`) in `aries-open-driver`: `FAST_INFO`, `DMA_POLL`, `SUBMIT_BATCH`. |
| `@GCX` | MXQv8-only 20-byte Graph Context Extension between `@MMA` and `@BDY`. |
| `Global4` / `Global8` | Core modes locking 1 cluster (`5` cores, trigger `0` or `5`) or both clusters (`10` cores, triggers `0` and `5`). |
| `Homogeneous dynamic A8` | LLM activation scaling for bias-free linears: compile with `in_scale = 1/127`, normalize each token by `max(\|x_t\|)`, rescale output by `max(\|x_t\|)`. |
| `hwmon` | Linux hardware monitoring device (`aries_hwmon.c`) exposing `temp1..4`, `in0..1`, `curr1..2`, `power1..2`, `pwm1`. |
| `IMEM` (`0xFF14`) | Per-core instruction RAM (`0x0080_0000` local, `0x0880_0000` global) booted by a `128 B` loader (or legacy `320 B` self-overwriting loader reloaded per run). |
| `ImemTracker` | Lock-free `[AtomicU64; 10]` table in `aries-open-runtime` tracking `(model_uid, sub_id)` per core slot for multi-model sharing. |
| `@INB` / `@IVG` | MXQv8 inline-relocated instruction variants (`@INB`) and ordered `(S, P)` predicate dispatch table (`@IVG`) for prefill/decode splitting. |
| `IOMMU DMA` | Strict IOMMU group translation (`/sys/kernel/iommu_groups/<N>/type == DMA`) faulting stray bus-master DMA. |
| `@IPT` / `@OPT` | `.mxq` input/output tensor descriptors (`dtype_code`, `tensor_flags`, shapes, dynamic axes, scales, zero-points, optional scatter-gather map). |
| `MAC_EXEC` | 64-bit ARIES MAC op (`0x10..0x13`) on `64 x 64` tiles with 10 5-bit regs and 8-bit flags; `regs[6]` selects W8/W4/W2 and `regs[0]`/`r63` select A16/O16. |
| `MLA100` | Mobilint PCIe `4.0 x8` single-ARIES card (16 or 32 GB LPDDR4X, `80 TOPS` INT8, `25 W` TDP). |
| `@MMA` | `.mxq` Model Metadata Archive holding big-endian MsgPack (`info`, `provenance`, `sg1`, optional `xylo_ext`). |
| `Multi` / `Single` | Core modes locking 1 cluster for batch-4 per cluster (`multi`, via global core) or 1 local core (`single`, up to 8 concurrent replicas). |
| `.mxq` (v7 / v8) | Plain, little-endian ARIES compiled model binary with `0x7856_3412` sentinels and wrapping 32-bit byte-sum checksums. |
| `.mxqpack` (`MXQP` v1/v2) | Open 4 KiB-aligned archive for `.mxq` subgraphs, host tensors, tokenizers, `xylo_ext`, `<= 64 MiB` `StreamChunkTable`, and MoE `ExpertTable`; v2 gates Hadamard, A16, and batched prefill extensions. |
| `OC_pair_B32` | W4xA8 `0xFF4C` layout packing adjacent OCs `(2*c, 2*c+1)` into low/high signed `i4` nibbles (32 B per IC lane). |
| `P3` | Parity/throughput protocol comparing open stack vs `qbruntime 1.6.0` on the same card (`200/200` bit-exact `max_abs_diff = 0.0`). |
| `PLDA SG-DMA` | 4-channel BAR0 scatter-gather DMA engine using 32-byte descriptors (max `16 MiB`/desc), polled `<= 64 KiB` or IRQ. |
| `Quarantine` | Driver safety state (`dma_quarantined`/`dma_dead`) after `dma_chan_stop()` failure: clears bus mastering and holds `dma_graveyard` pages until confirmed PCI reset. |
| `@RLC` | MXQv7 relocation section indexing 64-bit instruction words (`L0` `MOVI`, `L1` `DMA_LOAD` bank, `L2` `DMA_STORE` bank). |
| `@RMI` | `.mxq` runtime parameter descriptor mapped onto BAR4 RMI SRAM (`in_delta`, `out_delta`, `seq_len`, `cache_end`); compiler `< 1.4` needs direct local + global writes. |
| `SBR` | PCI Secondary Bus Reset (bit 6 of Bridge Control `0x3E` on a dedicated upstream bridge) recovering cores wedged across reloads. |
| `Scoreboard` | Hardware unit sync via `0x04`/`0x05`/`0x06` (`DEP_FIRST`/`DEP_MID`/`DEP_LAST`) and `0x00`/`0x02` (`DYN_DEP`). |
| `SRAM_08` | `0x08` region hazard/coherency tracker coordinating Activation SRAM across DMA, MAC, VEC, and SFU units. |
| `tiled64` | 64-channel blocked dynamic tensor layout `[C / 64, seq_len, 64]` for multi-token `0x0007` INT8 and `0x8003` IEEE-754 FP16 tensors. |
| `TTFT` | Time to first token: prompt encode through prefill and first sampled token ID, excluding model load. |
| `xylo_ext` | Backward-compatible `@MMA` MsgPack namespace (`schema_version = 1`) carrying `xylo_dyn_params`, `xylo_arch`, `xylo_io_hints`, `xylo_quant`, `xylo_mesh`, `xylo_hybrid`. |

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
