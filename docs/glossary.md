# ARIES Open-Stack Glossary

Definitions of hardware, container, ISA, quantization, driver, and benchmark terms used across `aries-open-suite`, `aries-open-driver`, `aries-open-runtime`, and `aries-open-compiler`.

| Term | Definition |
| --- | --- |
| `ARIES` (`aries-rb`) | Mobilint NPU architecture powering MLA100 PCIe cards (`target_arch = 3` in `.mxq` headers): 2 clusters, 8 local cores + 2 global cores, 16 GiB LPDDR4X across 4 x 4 GiB banks. |
| `BAR0` / `BAR2` / `BAR4` | PCIe Base Address Registers: BAR0 holds PLDA bridge/IRQ and 4 SG-DMA channels; BAR2 holds `SYS_REG` and `NPU_REG` (UC); BAR4 holds `512 MiB` internal IMEM/RMI/SRAM window (WC). |
| `@BDY` | Top-level `.mxq` section containing one or more compiled subgraph bundles (`@MTA`, `@CRE`, `@IPT`, `@OPT`, `@SQL`, `@BIN`, `@RMI`, `@CAD`, `@RLC` or `@INB`+`@IVG`). |
| `@BIN` | `.mxq` binary blob section storing `0xFF4C` weights, `0xFF44` post-MAC params, `0xFF48` LUTs/depthwise data, `0xFF40` instructions, and `0xFF14` IMEM bootstraps. |
| `BR_6b` | Conditional branch loop (`0x6B` `BLT`) used by `mxcc` `compile_aries_gemm` to iterate over OC-tiles and K-chunks while keeping per-core IMEM under `6 KiB`. |
| `@CAD` | `.mxq` cache descriptor section declaring on-card DDR KV-cache buffers (two per transformer layer on inspected LLMs). |
| `CQ` | Command-queue core trigger (`ARIES_IOC_POST_INFER_CQ`), writing `0x80` to `CORE_CONTROL` followed by `0x88, 0xC1, value, 0x00` to `CORE_CMD_IN`. |
| `core_st` | Per-core hardware status register (`0x0103_00000 + cl*0x1000 + hc*0x100`) logged by `aries-open-driver` on `WAIT_DONE` timeouts. |
| `@CRE` | `.mxq` core-slot capability section listing supported `(core_id, cluster_id, mode_mask)` combinations. |
| `FAST_ABI v1` | Xylolabs-authored private ioctl extensions (`0x80..0x82`) in `aries-open-driver`: `FAST_INFO`, `DMA_POLL`, and `SUBMIT_BATCH`. |
| `@GCX` | MXQv8-only 20-byte Graph Context Extension section between `@MMA` and `@BDY`. |
| `Global4` / `Global8` | Core allocation modes locking 1 cluster (`5` cores, trigger core `0` or `5`) or both clusters (`10` cores, trigger cores `0` and `5`) for low latency and large models. |
| `Homogeneous dynamic A8` | LLM activation scaling for bias-free linear layers: compile with `in_scale = 1/127`, normalize each token by `max(|x_t|)` at runtime, and rescale output by `max(|x_t|)`. |
| `hwmon` | Standard Linux hardware monitoring subsystem registered by `aries_hwmon.c` exposing `temp1..4`, `in0..1`, `curr1..2`, `power1..2`, and `pwm1`. |
| `IMEM` (`0xFF14`) | Per-core instruction memory (`0x0080_0000` local, `0x0880_0000` global) initialized by a `128 B` bootstrap (or legacy `320 B` self-overwriting bootstrap requiring per-run reload). |
| `ImemTracker` | Lock-free `[AtomicU64; 10]` ownership table in `aries-open-runtime` tracking which `(model_uid, sub_id)` bootstrap resides on each core slot to allow multi-model sharing without clobbering. |
| `@INB` / `@IVG` | MXQv8 sections storing inline-relocated instruction variant blobs (`@INB`) and the ordered `(S, P)` predicate dispatch table (`@IVG`) for prefill/decode splitting. |
| `IOMMU DMA` | Strict Linux IOMMU group translation mode (`/sys/kernel/iommu_groups/<N>/type == DMA`) required so stray device DMA faults instead of corrupting host memory. |
| `@IPT` / `@OPT` | `.mxq` input and output tensor descriptor sections (`dtype_code`, `tensor_flags`, shapes, dynamic axes, scales, zero-points, optional scatter-gather host copy map). |
| `MAC_EXEC` | 64-bit ARIES systolic multiply-accumulate instruction (`0x10..0x13`) packing 10 5-bit register indices (`r0..r31`) and 8-bit mode flags; `regs[6]` bit 14 (`0x4000`) selects W4xA8. |
| `MLA100` | Mobilint PCIe `4.0 x8` single-ARIES accelerator card (`16 GiB` LPDDR4X, `80 TOPS` INT8, `25 W` TDP). |
| `@MMA` | `.mxq` Model Metadata Archive holding big-endian MessagePack metadata (`info`, `provenance`, `sg1`, and optional backward-compatible `xylo_ext`). |
| `Multi` / `Single` | Core modes locking 1 cluster (`multi`) or 1 local core (`single`, up to 8 concurrent replicas across both clusters). |
| `.mxq` (v7 / v8) | Plain, little-endian Mobilint ARIES compiled model binary container with `0x7856_3412` sentinels and wrapping 32-bit byte-sum checksums. |
| `.mxqpack` (`MXQP` v1) | Xylolabs open single-file 4 KiB-aligned bundle format packaging multiple `.mxq` subgraphs, host tensors, tokenizers, `xylo_ext`, `<= 64 MiB` `StreamChunkTable`, and MoE `ExpertTable` with CRC-32/SHA-256. |
| `OC_pair_B32` | Silicon-confirmed W4xA8 `0xFF4C` weight layout packing adjacent output channels `(2*c, 2*c+1)` into low/high signed `i4` nibbles (32 bytes per input-channel lane). |
| `P3` | Parity and throughput protocol comparing open (`aries-open-runtime` + `aries-open-driver`) against official `qbruntime 1.6.0` on the same card (`200/200` bit-exact `max_abs_diff = 0.0`). |
| `PLDA SG-DMA` | 4-channel scatter-gather DMA engine in BAR0 using 32-byte descriptors (max `16 MiB` per descriptor), supporting polled fast path (`<= 64 KiB`) and IRQ mode. |
| `Quarantine` | Driver safety state (`dma_quarantined` / `dma_dead`) triggered if a DMA channel fails `dma_chan_stop()`: clears PCI bus mastering and holds pinned pages in `dma_graveyard` until confirmed PCI function reset. |
| `@RLC` | MXQv7 relocation section indexing 64-bit instruction words to patch (`L0` `MOVI`, `L1` `DMA_LOAD` bank, `L2` `DMA_STORE` bank). |
| `@RMI` | `.mxq` runtime memory/parameter descriptor mapped onto BAR4 RMI SRAM (`in_delta`, `out_delta`, `seq_len`, `cache_end`); compiler `< 1.4` graphs require direct writes to local + global RMI SRAMs. |
| `SBR` | PCI Secondary Bus Reset (cycling bit 6 of Bridge Control `0x3E` on a dedicated upstream bridge) used to recover cores wedged across driver reloads. |
| `Scoreboard` | Hardware unit synchronization via `0x04`/`0x05`/`0x06` (`DEP_FIRST`/`DEP_MID`/`DEP_LAST`) encoding `lo = (SIGNAL << 16) | WAIT`. |
| `SRAM_08` | `0x08` region hazard/coherency tracker instruction coordinating Activation SRAM producers and consumers across DMA and MAC units. |
| `tiled64` | 64-channel blocked dynamic sequence tensor layout `[C / 64, seq_len, 64]` used for multi-token `0x0007` INT8 and `0x8003` IEEE-754 FP16 boundary tensors. |
| `TTFT` | Time to first token: elapsed time from prompt encoding through prefill and first sampled token ID, excluding initial model load. |
| `W4A8` / `W8A8` | Weight/activation bitwidth combinations supported by `mxcc` on ARIES silicon (4-bit or 8-bit weights with 8-bit signed activations). |
| `xylo_ext` | Backward-compatible `@MMA` MessagePack namespace (`schema_version = 1`) carrying `xylo_dyn_params`, `xylo_arch`, `xylo_io_hints`, `xylo_quant`, `xylo_mesh`, and `xylo_hybrid`. |

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
