<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# ARIES hardware architecture

Host-visible architecture, address map, instruction set, and measured limits of the Mobilint ARIES NPU on MLA100, based on public Mobilint documentation, our open driver/runtime/compiler, and measurements on one MLA100 card (firmware `1.2.8`).

## Chip and card

| Item | Value |
| --- | --- |
| Silicon | Custom SoC on Samsung Foundry 14 nm FinFET, developed with SEMIFIVE (March 2024 Mobilint/SEMIFIVE mass-production press release) |
| Peak compute | 80 TOPS (INT8) |
| NPU cores | 8 local cores in 2 clusters of 4, plus 1 global coordinator core per cluster |
| Card memory | 16 GB LPDDR4X on the PCIe card; 16 or 32 GB on the MXM module |
| Memory bandwidth | 66.7 GB per second (LPDDR4X) |
| Host link | PCIe 4.0 x8 (16 GT/s) |
| Power | 25 W TDP, DC +12 V input |
| Form factor | Single-slot PCIe card (167 x 71 x 16 mm, fan); MXM 3.1 Type A module (82 x 80 mm) |
| Clocks | NPU 1,250 MHz, NoC 1,000 MHz while active, read live from the card's clock registers (Hz) |
| PCI ID | `0x209F:0x0000` |

## Compute organization

The driver and runtime address ten core slots. Hardware indices appear directly in register and SRAM addresses.

| Flat slot | Cluster | Hardware index | Role |
| ---: | ---: | ---: | --- |
| 0 | 0 | 8 | Global core |
| 1..4 | 0 | 0..3 | Local cores |
| 5 | 1 | 8 | Global core |
| 6..9 | 1 | 0..3 | Local cores |

Each local core runs asynchronous units coordinated by a hardware scoreboard:

| Scoreboard bit | Unit |
| --- | --- |
| `0x0001`, `0x0002` | MAC engines 0 and 1 |
| `0x0004` | MAC output stage: bias, requantization, activation |
| `0x0008` | VEC unit: vector, pooling, depthwise |
| `0x0010` | SFU: special functions and lookup tables |
| `0x0020` | DMA unit 0: DDR to activation SRAM |
| `0x0040` | DMA unit 1: DDR to IMEM, parameter, LUT, and weight SRAM |
| `0x0100` | Sync unit 3: activation SRAM to MAC handoff |
| `0x0200` | Sync unit 4: MAC to activation SRAM or store handoff |
| `0x0400` | DMA unit 5: activation SRAM to DDR |
| `0x0800` | Local-core `0x70` cluster barrier channel (`Global4` / `Global8`) |
| `0xC000` | `SRAM_08` region hazard tracker |

In `Global4` and `Global8` streams, the cluster global core kicks its local cores by writing per-core control registers at `0x0_1030_0008 + core * 0x100`, matching the host-side `NPU_REG` offsets.

## Address map

### Host BARs

| BAR | Host mapping | Minimum length | Contents |
| --- | --- | --- | --- |
| BAR0 | Uncached | `0x500` | PLDA PCIe bridge: interrupt mask/status, 4 DMA channels at `0x400 + ch * 0x40` |
| BAR2 | Uncached | `0x0FC2_0000` | `SYS_REG` (NPU `0x0_1000_0000`, 64 KiB) at `+0x0F80_0000`; `NPU_REG` (NPU `0x0_1030_0000`, 64 KiB) at `+0x0FC1_0000` |
| BAR4 | Write-combining | `0x2000_0000` (512 MiB) | On-chip SRAM window, NPU `0x1_0000_0000` to `0x1_2000_0000` |

### NPU physical addresses

| Range | Contents |
| --- | --- |
| `0x0_1000_0000` to `0x0_1001_0000` | System registers |
| `0x0_1030_0000` to `0x0_1031_0000` | NPU registers: per-core block at `+ cluster * 0x1000 + index * 0x100`, cluster IRQ at `+ 0x938 + cluster * 0x1000`, monitor/firmware words at `+ 0x2014` to `+ 0x207C` |
| `0x1_0000_0000` to `0x1_2000_0000` | On-chip SRAM window |
| `0x8_0000_0000 + bank * 0x1_0000_0000` | LPDDR4X, 4 GiB per bank (4 banks on 16 GiB MLA100, up to 8 in driver) |

Observed on-chip SRAM addresses follow `0x1_0000_0000 + cluster * 0x0_1000_0000 + index * 0x0100_0000 + offset`: index `0..3` for local cores, `8` for the global core, `9` for cluster L2 SRAM (`16 MiB` window at `0x1_0900_0000` and `0x1_1900_0000`), and `0xB` for the broadcast scratch aperture used by gang-dispatch streams.

Core DMA instructions carry a 32-bit address register and a 4-bit bank field patched from bits `35:32` during relocation (`0` for local core SRAM, `1` for cluster SRAM/IMEM, `8..0xB` for DDR banks `0..3`). All observed NPU physical addresses fit in 36 bits, and one core DMA cannot cross a 4 GiB bank boundary, matching the driver's single-bank allocation rule.

### Per-core window

Offsets inside a core's 16 MiB aperture. Local programs use core-relative addresses, so one single-core binary runs on any of the eight local cores by changing only the IMEM upload target and DDR relocation.

| Offset | Name | Use |
| --- | --- | --- |
| `0x0000_0000`, `0x0010_0000`, `0x0020_0000` | `SRAM_ACT_0A`, `1A`, `2A` | Activation slots, bank A (`128 KiB` physical slot cap in batched compiler) |
| `0x0030_0000`, `0x0040_0000`, `0x0050_0000` | `SRAM_ACT_0B`, `1B`, `2B` | Activation slots, bank B (ping-pong with A) |
| `0x0060_0040` | Scratch | Cold-start drain, engine init, completion epilogue |
| `0x0080_0000` | IMEM | 128-byte bootstrap, then the loaded program |
| `0x0081_FFC0` | Done doorbell | Written by the program epilogue |
| `0x0090_0000` | Parameter SRAM | `0xFF44` post-MAC records (512 B or 640 B per 64 output channels; compiler chunks up to 64 KiB) |
| `0x00A0_0000` | LUT SRAM | `0xFF48` lookup tables, depthwise, and VEC/SFU coefficient records |
| `0x00B0_0000`, `0x00B2_0000` | Weight SRAM B0, B1 | Ping-pong weight banks (`128 KiB` spacing) |
| `0x00C0_0000` | RMI SRAM | Dynamic runtime parameters written by host (`seq_len`, `cache_end`) |

## Card memory and host interface

- DDR banks: `aries_open.ko` computes bank count from `dram_type` in the card info block as `clamp((1 << (dram_type + 1)) / 4, 1, 8)` (4 banks on a 16 GiB MLA100). Weights, parameters, instruction streams, I/O tensors, and KV caches reside in DDR; core DMA units stage tiles into SRAM per layer.
- Host DMA: the PLDA PCIe bridge exposes 4 scatter-gather channels (`ch0`/`ch2` host-to-card, `ch1`/`ch3` card-to-host; card side AXI master 0) using 32-byte descriptors up to 16 MiB each. The driver polls transfers up to 64 KiB and uses interrupts above that. If a channel fails to report stopped on abort, the driver clears bus mastering and quarantines mapped pages until a PCI function reset. Host DMA into cluster L2 SRAM is rejected (`-EINVAL`); 4-byte BAR access and BAR4 `mmap` still reach it.
- Interrupts: bridge status bits `0..3` signal DMA channel `0..3` completion, `8..11` signal DMA errors, and bit `24` signals any-core NPU completion (32-vector MSI/MSI-X maps vectors directly to status bits; single-vector mode multiplexes all sources). Finishing cores flip their bit in `NPU_DONE_TOGGLE` (`0x0_1030_207C`, 10 bits).
- Core control (`CORE_CONTROL` at `+0x08`, `CORE_CMD_IN` at `+0x0C`): direct start writes `0x08`, `0x01`, `0x00` 1 us apart; command-queue start writes `0x80` to `CORE_CONTROL` then `0x88`, `0xC1`, value, `0x00` to `CORE_CMD_IN`; stop writes `0x02`; soft reset writes `0x08` then `0x00` after 1 us.
- Firmware and telemetry: firmware `1.2.x` exposes version (`major << 16 | minor`, patch in `0xCCCC` word), temperatures (bus, NPU, memory, PCIe, misc), power/voltage/current for total and selectable extra rails (6 PMIC decoders), fan duty, throttle level, and 2-bit chip ID. The driver ungates clocks on first active open and re-gates them when active FDs and VMAs drop to zero. Interrupt mode requires firmware `0.12+`.

## Program execution

A `.mxq` container stores metadata, tensor descriptors, DDR blobs (`0xFF4C` weights, `0xFF44` post-MAC params, `0xFF48` LUTs/depthwise, `0xFF40` instructions, `0xFF14` bootstrap), and relocations ([container format](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/container-format.md)).

Load sequence:

1. Allocate DDR per bank and patch relocations (`MOVI` immediates for low 32 bits, DMA bank nibbles for 4 GiB banks).
2. Upload blobs to DDR in chunks of at most 64 MiB.
3. Write the 128-byte bootstrap into each target core's IMEM.

Inference sequence:

1. Quantize inputs on host, scatter into padded device layout (channels padded to 64), and DMA to the DDR input arena.
2. Write `@RMI` parameter words over BAR4.
3. Lock cores and start the dispatch core (local core in `Single`; global coordinator core(s) otherwise).
4. On cold entry, the bootstrap copies `0xFF40` from DDR into IMEM in 4 KiB chunks and jumps to word 1; warm runs skip the copy. Legacy 320-byte bootstraps overwrite themselves and must be reloaded each run.
5. The stream primes engines (two dummy MAC cycles, one VEC, one SFU), stages weights (`B0`/`B1`), parameters, and activations per layer, runs `MAC_EXEC`, writes outputs to activation SRAM, and stores results to DDR via DMA unit 5.
6. The epilogue writes the doorbell at `0x0081_FFC0`, followed by `FENCE` and seven `HALT` words. Host waits on `NPU_DONE_TOGGLE`, reads outputs over DMA, and dequantizes.

## Instruction set

Instructions are 64-bit little-endian words `(lo, hi)` with major opcode in `hi[31:24]`, 64 scalar 32-bit registers (`r0` = 0), and an 8-byte-aligned byte PC. Full bit layouts live in the [ISA reference](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/isa.md).

| Opcode | Name | Status on compiler `main` |
| --- | --- | --- |
| `0x00`, `0x02` | `DYN_DEP` | Register-sourced scoreboard words, bit-exact |
| `0x04..0x06` | `DEP_FIRST`/`MID`/`LAST` | Immediate scoreboard `lo = SIGNAL << 16 \| WAIT`, bit-exact |
| `0x08` | `SRAM_08` | Region hazard tracker (`0x0, 0x3, 0x4, 0x7, 0x9, 0xa, 0xd, 0xe`), bit-exact |
| `0x0C` | `DMA_2D` / `DMA_SYNC` | 2-D strided DMA with source/destination bank nibbles, bit-exact |
| `0x10..0x13` | `MAC_EXEC` | 10-reg systolic MAC: `W8`/`W4`/`W2`, `A8`/`A16`, `O8`/`O16`, ReLU (`0x01`), 640 B PWL LUT (`0x03`), `3x3` s=1/s=2 Conv2D, bit-exact |
| `0x14..0x17` | `VEC_EXEC` | Strided copy (`0x00`), MaxPool (`0x10`), AvgPool (`0x18`), `3x3` DWConv (`0x80`) bit-exact; `0x30` zero-hang |
| `0x18..0x1B` | `SFU_EXEC` | Zero-fill (`0x12`) bit-exact; `0x08/0x48/0x68/0xE0/0xE8/0xF3` zero-hang |
| `0x20`, `0x24`, `0x2C`, `0x2E` | `MOVI`, `MOVI_PAIR`, `MOV_PAIR`, `MOV_REG` | Immediate and register moves, bit-exact |
| `0x30`, `0x32` | `LOOP_AGEN` | Major opcode known |
| `0x48`, `0x49`, `0x4C`, `0x4D`, `0x50` | `ALU_IMM`, `ALU_REG` | Add, sub, mul, and, shifts bit-exact |
| `0x54`, `0x56` | `PARAM_CFG` | Major opcode known |
| `0x68`, `0x6A`, `0x6B` | `BRANCH`/`NOP_STALL`, `BEQ`, `BLT` | Control flow and hardware GEMM loops, bit-exact |
| `0x6C` | `FENCE` | Pipeline/DMA barrier, bit-exact |
| `0x70` | `GLOBAL_70` | `Global4` intra-cluster and `Global8` inter-cluster (`0x0410`) barriers, bit-exact |
| `0x77` | `CTRL_77` | Scalar control register op (`r45=0`, `r44=1` after `engine_init`), bit-exact |
| `0x7C` | `HALT` | Program terminator (7 local, 9 global), bit-exact |

`MAC_EXEC` selects weight width via `regs[6]` (`offset << 10` for W8, `offset << 11 | 0x4000` for W4, `offset << 12 | 0x8000` for W2) and 16-bit planar `PL_HL_S8S8` activations via `regs[0]` (`0x2000` A16, `0x1000` O16), `r63`, and `regs[9]`.

## Data layout and requantization

| Item | Layout |
| --- | --- |
| INT8 weights (`0xFF4C`) | `[OC/64, IC/64, KH, KW, 64_ic, 64_oc]`, 4,096 B per `64 x 64` tile |
| INT4 weights (`0xFF4C`) | 2,048 B per tile; byte `ic * 32 + c` packs OC `2c` (low nibble) and `2c + 1` (high nibble) |
| INT2 weights (`0xFF4C`) | 1,024 B per tile; byte `ic * 16 + c` packs 4 OCs `4c..4c+3` LSB to MSB in 2-bit two's complement |
| Linear layers (`IC >= 128`) | K-tiles interleaved even/odd per 32-tile super-chunk (pass A reads bank A, pass B reads bank B) |
| Activations (`0x0007` INT8 / `PL_HL_S8S8` A16) | Channel-last padded to 64; multi-token LLM tensors use `[C/64, seq, 64]`; A16/O16 uses two planar 64-byte signed slices `V = 256 * hi_s8 + lo_s8` |
| Boundary FP16 (`0x8003`) | IEEE-754 binary16, flat or 64-channel `tiled64` |

Weights are symmetric per output channel. Each 64-OC group carries a 512-byte `0xFF44` post-MAC record (or 640 bytes with inline 4x16 PWL activation LUT):

| Bytes | Content |
| --- | --- |
| `0..191` | 24-bit signed bias, 3 byte planes |
| `192..319` | Q0.16 multiplier for non-negative accumulators |
| `320..447` | Q0.16 multiplier for negative accumulators |
| `448..479` | 4-bit per-channel relative shift nibbles, 2 per byte |
| `480..495` | Zeros (or 2-bit per-channel PWL LUT selectors when `byte[496] & 0x80` is set) |
| `496` | Per-tile base shift (`blk_min_sh + 23` for O8; `+8` offset for O16; bit 7 enables inline LUT) |

The MAC accumulator saturates at signed 30-bit bounds `[-2^29, 2^29 - 1]`. After adding the 24-bit bias, sign selects the positive or negative Q0.16 multiplier and post-MAC scaling computes `y = sat(round_half_up(acc * m / 2^(b496 + nib - 7)))` (with `- 15` for O16), rounding exact halves toward `+infinity` on both silicon and `mxcc-sim` / `aries-open-runtime`.

## Core modes and LLM execution

| Mode | Scope | Lock and trigger |
| --- | --- | --- |
| `Single` | Up to 8 independent local-core streams | 1 local core; trigger that core |
| `Multi` | Batch-4 per cluster coordinated by global core | 1 cluster (5 cores); trigger global core |
| `Global4` | 1 input split across 4 local cores of 1 cluster | 1 cluster (5 cores); trigger global core |
| `Global8` | 1 input split across all 8 local cores | Both clusters (10 cores); trigger both global cores |

Models built by Mobilint compiler `< 1.4` do not broadcast RMI words from the global core to local cores, so the runtime writes local and global RMI SRAMs directly.

Public Mobilint LLM bundles ship one `decoder.mxq` keeping attention, norms, RoPE, INT8 KV cache (`@CAD`, two DDR buffers per layer, 16,384 tokens: e.g., 96 MiB on Qwen2.5-0.5B, 896 MiB on Qwen3-1.7B), and LM head on NPU, switching `@INB` instruction variants per `(S, P)` step via `@IVG` while host handles tokenization, embeddings, and sampling. `Llama-3.1-8B` takes 7,550.8 MiB across DDR banks 0 and 1.

`mxcc compile-llm` emits per-projection or vertically fused GEMM subgraphs in `.mxqpack` (`MXQP` v1/v2) and runs RMSNorm, RoPE, SwiGLU/GeGLU, and attention on host with SIMD kernels, using homogeneous dynamic A8 scaling (or `A16`/`O16` and `--hadamard` rotation) plus optional batched prefill overlap.

## Measured characteristics

All rows: firmware `1.2.8`, `aries-open-driver@a1bfa28`, strict IOMMU `DMA`, AMD Ryzen 5 9600X host (64 GB DDR5-5200, Ubuntu 26.04.1 LTS, Linux 7.0.0-48-generic), batch 1 unless stated; full tables live in [npu-benchmarks][nb] and [validation-and-results.md](validation-and-results.md).

Vision (224 x 224 INT8, `aries-open-runtime@5f6424e` vs `qbruntime 1.6.0`, every row matched 200/200 images bit-for-bit):

| Model | Mode | Open FPS | Official FPS | 1-in-flight C ABI (ms) | Card power (W) |
| --- | --- | ---: | ---: | ---: | ---: |
| AlexNet | Single | 1,027.5 | 1,023.3 | 1.59 | 25.55 |
| ResNet50.tv1 | Single | 1,976.2 | 1,990.5 | 1.61 | 27.65 |
| ResNet50.tv1 | Global4 | 1,356.9 | 1,389.3 | 1.28 | 25.15 |
| ResNet50.tv1 | Global8 | 862.0 | 889.4 | 1.19 | 22.04 |
| MobileNet_V2 | Single | 9,834.1 | 10,253.9 | 0.63 | 25.89 |
| MobileNet_V2 | Global4 | 5,103.8 | 5,461.0 | 0.41 | 21.87 |
| MobileNet_V2 | Global8 | 2,832.2 | 3,059.8 | 0.40 | 19.73 |

LLM greedy decode:

| Model | Stack and mode | Resident DDR (MiB) | Decode (tokens/s) |
| --- | --- | ---: | ---: |
| Qwen2.5-0.5B-Instruct | Open runtime, Global8 | 1,628.0 | 137.84 |
| Qwen2.5-0.5B-Instruct | Open runtime, Single | 489.1 | 119.63 |
| Llama-3.2-1B-Instruct | Open runtime, Global8 | 3,420.4 | 72.18 |
| Llama-3.1-8B-Instruct | Open runtime, Global8 | 7,550.8 | 13.92 |
| Llama-3.1-8B-Instruct | Official, batch 16 | - | 85.71 |
| A.X-3.1-Light, W4A8 + W8 head | `mxcc`, 1 core | 3,483.25 | 11.87 |
| A.X-3.1-Light, W4A8 + W8 head | `mxcc`, 4 cores fused | 3,497.31 | 14.70 |
| A.X-3.1-Light, W4A8 + W8 head | `mxcc`, 8 cores fused | 3,521.31 | 14.51 |
| A.X-3.1-Light, W8A8 | `mxcc`, 8 cores fused | 6,593.31 | 8.37 |

Measured takeaways:

- Batch-1 LLM decode is DDR-bandwidth limited: dividing resident weight bytes by NPU time per token gives about 45 GB per second on 1 core and 55-59 GB per second on 4-8 cores (82-88% of the 66.7 GB per second spec), so scaling from 4 to 8 cores does not speed up batch-1 decode (14.70 vs 14.51 tokens per second).
- Batching scales compute throughput: official batch-16 decode on Llama-3.1-8B reaches 85.71 tokens per second (~6x batch 1).
- Small CNNs see minimal single-stream latency gain from a second cluster (MobileNet_V2: 0.41 ms Global4 vs 0.40 ms Global8; ResNet-50: 1.28 vs 1.19 ms).
- Measured card power can exceed the 25 W TDP rating during vision sweeps (27.65 W on ResNet-50 Single; up to 29.74 W in the official catalog), while official LLM rows run at 20.9-24.9 W.

## Open questions

1. Physical MAC array split between engines 0 and 1; W4 and W2 peak throughput relative to INT8; whether global cores execute compute ops.
2. Exact physical capacities of weight, parameter, LUT, IMEM, RMI, and cluster L2 SRAMs (activation slot physical limit is 128 KiB per slot).
3. How multi-megabyte instruction streams in public bundles page through IMEM.
4. Exact DDR interleaving and any bank-to-cluster affinity.
5. Exact `0xFF48` polynomial coefficient formulas for `VEC fl=0x30` and `SFU` modes (`0x08/0x48/0x68/0xE0/0xE8/0xF3`), plus `MAC_EXEC fl=0x08` upsample taps and `regs[6] = 0xC000`.
6. Why host DMA into cluster L2 SRAM is rejected and whether the card exposes MSI-X or multi-message MSI only.

## References

- Mobilint MLA100 PCIe card: https://www.mobilint.com/products/aries/mla100-pcie-card
- Mobilint ARIES: https://www.mobilint.com/products/aries
- Mobilint MLA100 MXM: https://www.mobilint.com/products/aries/mla100-mxm
- Mobilint ARIES docs: https://docs.mobilint.com/aries/en/latest/
- Mobilint Core Mode docs: https://docs.mobilint.com/aries/en/latest/core-mode/
- Exhibitor listing (memory bandwidth): https://www.singaporetechnologyweek.com/exhibitor-products/premises-ai-inference-accelerator
- MLA100 MXM launch (eight cores): https://embeddedvisionsummit.com/?p=25628
- SEMIFIVE/Mobilint ARIES 14 nm mass-production press release (March 2024): https://design-reuse.com/news/55977/semifive-14nm-ai-inference-soc-platform.html
- "Mobilint's ARIES: Chip for Edge AI", ICCE-Asia 2023: https://ieeexplore.ieee.org/document/10326331
- Benchmarks: [npu-benchmarks][nb]
- Code: [aries-open-driver](https://github.com/XylolabsInc/aries-open-driver), [aries-open-runtime](https://github.com/XylolabsInc/aries-open-runtime), [aries-open-compiler](https://github.com/XylolabsInc/aries-open-compiler)

[nb]: https://github.com/XylolabsInc/npu-benchmarks/blob/main/docs/mobilint-mla100.md

## License

Apache-2.0. Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
