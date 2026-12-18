<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# ARIES hardware architecture

What the Mobilint ARIES NPU on the MLA100 card looks like from the host and from a compiled program, as far as public Mobilint material, our open driver, runtime and compiler, and measurements on one MLA100 (firmware `1.2.8`) show it.

## Chip and card

| Item | Value |
| --- | --- |
| Silicon | Custom SoC on Samsung Foundry 14 nm FinFET, built with SEMIFIVE; mass production announced March 2024 |
| SoC platform | SEMIFIVE's 14 nm AI inference platform has a quad-core 64-bit CPU, 8 lanes of PCIe 4.0 and 4-channel LPDDR4; ARIES carries the same blocks (inferred) |
| Peak compute | 80 TOPS, INT8 |
| NPU cores | 8 local cores in 2 clusters of 4, plus one global core per cluster that coordinates the cluster |
| Card memory | 16 GB LPDDR4X on the PCIe card; 16 or 32 GB on the MXM module |
| Memory bandwidth | 66.7 GB per second |
| Host link | PCIe 4.0 x8 |
| Power | 25 W TDP, DC +12 V input |
| Form factor | Single-slot PCIe card, 167 x 71 x 16 mm, heatsink and fan; MXM 3.1 Type A module, 82 x 80 mm |
| Clocks | NPU 1,250 MHz, NoC 1,000 MHz while active, read from the card's clock registers (in Hz) |
| PCI ID | `0x209F:0x0000` |

Two consistency checks:

- 80 TOPS at 1.25 GHz is 32,000 MACs per cycle. Eight local cores with one 64 x 64 INT8 array each give 32,768 MACs, or 81.9 TOPS, which matches the 64 x 64 weight tile the compiler emits (inferred). The scoreboard names two MAC engines per core, so the array may be split in two halves.
- 66.7 GB per second on LPDDR4X (at most 4,266 MT/s) implies a 128-bit bus at about 4,167 MT/s, consistent with four 32-bit channels (inferred).

## Compute organization

The driver and runtime address ten core slots. The hardware index is the one used in register and SRAM addresses.

| Flat slot | Cluster | Hardware index | Role |
| ---: | ---: | ---: | --- |
| 0 | 0 | 8 | Global core |
| 1..4 | 0 | 0..3 | Local cores |
| 5 | 1 | 8 | Global core |
| 6..9 | 1 | 0..3 | Local cores |

A local core contains these asynchronous units, each with a bit in the hardware scoreboard:

| Scoreboard bit | Unit |
| --- | --- |
| `0x0001`, `0x0002` | MAC engines 0 and 1 |
| `0x0004` | MAC output stage: bias, requantization, activation |
| `0x0008` | VEC unit: vector, pooling, depthwise |
| `0x0010` | SFU: special functions and lookup tables |
| `0x0020` | DMA unit 0: DDR to activation SRAM |
| `0x0040` | DMA unit 1: DDR to IMEM, parameter, LUT and weight SRAM |
| `0x0100` | Sync unit 3: activation SRAM to MAC handoff |
| `0x0200` | Sync unit 4: MAC to activation SRAM or store handoff |
| `0x0400` | DMA unit 5: activation SRAM to DDR |
| `0xC000` | `SRAM_08` region hazard tracker |

The global core starts its local cores by writing the same per-core control registers the host uses (`0x0_1030_0008 + core * 0x100`), so the NPU register block is visible on-chip at its host-side NPU address (inferred).

## Address map

### Host BARs

| BAR | Host mapping | Minimum length | Contents |
| --- | --- | --- | --- |
| BAR0 | uncached | `0x500` | PLDA PCIe bridge: interrupt mask and status, 4 DMA channels at `0x400 + ch * 0x40` |
| BAR2 | uncached | `0x0FC2_0000` | `SYS_REG` (NPU `0x0_1000_0000`, 64 KiB) at BAR offset `0x0F80_0000`; `NPU_REG` (NPU `0x0_1030_0000`, 64 KiB) at BAR offset `0x0FC1_0000` |
| BAR4 | write-combining | `0x2000_0000` (512 MiB) | On-chip SRAM window, NPU `0x1_0000_0000` to `0x1_2000_0000` |

The driver checks these minimum lengths; the card's actual BAR sizes are not recorded here.

### NPU physical addresses

| Range | Contents |
| --- | --- |
| `0x0_1000_0000` to `0x0_1001_0000` | System registers |
| `0x0_1030_0000` to `0x0_1031_0000` | NPU registers: per-core block at `+ cluster * 0x1000 + index * 0x100`, cluster IRQ at `+ 0x938 + cluster * 0x1000`, monitor and firmware words at `+ 0x2014` to `+ 0x207C` |
| `0x1_0000_0000` to `0x1_2000_0000` | On-chip SRAM (see below) |
| `0x8_0000_0000 + bank * 0x1_0000_0000` | LPDDR4X, 4 GiB per bank: 4 banks on a 16 GiB card, up to 8 |

The on-chip window decodes as `0x1_0000_0000 + cluster * 0x0_1000_0000 + index * 0x0100_0000 + offset` with a 24-bit offset (inferred from every known address). Index 0..3 is a local core, 8 the global core, 9 the cluster L2 SRAM (16 MiB window at `0x1_0900_0000` and `0x1_1900_0000`). A compiler branch probe also targets index 0xB as a broadcast scratch area, which suggests a broadcast alias to the local cores (inferred).

Core DMA instructions carry a 32-bit register address and a 4-bit bank field, and relocation patches that field with bits 35:32 of the address delta. The bank field is therefore address bits 35:32: 0 for the core's own SRAM, 1 for the on-chip window, 8 to 0xB for DDR banks 0 to 3 (inferred). So one core DMA cannot cross a 4 GiB boundary, which fits the driver rule that one DDR allocation stays inside one bank. The compiler, runtime and driver docs call these addresses 40-bit; every address seen so far fits in 36 bits.

### Per-core window

Offsets inside a core's 16 MiB window. Local programs use them as core-relative addresses: the runtime runs one single-core program on all eight local cores by changing only the IMEM target and the DDR relocation, with bit-exact results.

| Offset | Name | Use |
| --- | --- | --- |
| `0x0000_0000`, `0x0010_0000`, `0x0020_0000` | `SRAM_ACT_0A`, `1A`, `2A` | Activation slots, bank A |
| `0x0030_0000`, `0x0040_0000`, `0x0050_0000` | `SRAM_ACT_0B`, `1B`, `2B` | Activation slots, bank B (ping-pong with A) |
| `0x0060_0040` | scratch | Cold-start drain, engine init, epilogue |
| `0x0080_0000` | IMEM | 128-byte bootstrap, then the program |
| `0x0081_FFC0` | done doorbell | Written by the program epilogue |
| `0x0090_0000` | parameter SRAM | `0xFF44` post-MAC records, 512 B per 64 output channels |
| `0x00A0_0000` | LUT SRAM | `0xFF48` lookup tables, depthwise records |
| `0x00B0_0000`, `0x00B2_0000` | weight SRAM B0, B1 | Ping-pong weight banks |
| `0x00C0_0000` | RMI SRAM | Runtime parameters written by the host (`seq_len`, `cache_end`) |

Only address spacing is known, not capacity: activation slots sit 1 MiB apart, weight banks 128 KiB apart, and the doorbell at IMEM `+ 0x1_FFC0` suggests an IMEM window of at least 128 KiB. The compiler fills at most 64 KiB of parameter SRAM and 128 KiB of one weight bank per chunk.

## Card memory

- Bank count comes from `dram_type` in the driver info block: `(1 << (dram_type + 1)) / 4`, clamped to 1..8. That block overlays the PCI subsystem IDs, so `dram_type` is bits 2:0 of the subsystem device ID, and a 16 GiB card reports 3 (inferred).
- The driver gives out whole banks; no region is reserved for firmware.
- KV caches, weights, parameters, instruction streams and I/O tensors all live in DDR. SRAM is staged per layer by the core DMA units.

## Host interface

### DMA

- Host DMA uses the PLDA bridge engine: channels 0 and 2 move host to card, 1 and 3 card to host. The card side is AXI master 0.
- 32-byte descriptors (status, control, next, source, destination), up to 16 MiB each, chained in coherent pages.
- The driver polls transfers up to 64 KiB and uses interrupts above that. A channel must report stopped before its pages are unpinned; if it does not, the driver turns off bus mastering until a PCI function reset.
- The driver refuses host DMA into cluster L2 SRAM. Four-byte BAR access and BAR4 mappings still reach it.

### Interrupts

| Bridge status bit | Source |
| ---: | --- |
| 0..3 | DMA channel 0..3 done |
| 8..11 | DMA channel 0..3 error |
| 24 | NPU done, any core |

With 32 MSI vectors the vector number equals the status bit; otherwise one vector serves all sources. The finishing core is found in `NPU_DONE_TOGGLE` (`0x0_1030_207C`): ten bits, bit `slot` flips per completion.

### Core control

| Action | Register writes (`CORE_CONTROL` at `+0x08`, `CORE_CMD_IN` at `+0x0C`) |
| --- | --- |
| Direct start | `0x08`, `0x01`, `0x00` on `CORE_CONTROL`, 1 us apart |
| Command-queue start | `0x80` on `CORE_CONTROL`, then `0x88`, `0xC1`, value, `0x00` on `CORE_CMD_IN` |
| Stop | `0x02` |
| Soft reset | `0x08`, then `0x00` after 1 us |

A program ends by writing the doorbell word through DMA unit 1, then `FENCE` and seven `HALT` words; the done toggle flips and status bit 24 rises. Whether firmware or hardware flips the toggle is open.

### Firmware and telemetry

Firmware `1.2.x` exposes its version (`major << 16 | minor`, patch in a `0xCCCC` word), card temperatures (bus, NPU, memory, PCIe, misc), power, voltage and current for a total and a selectable extra rail (six PMIC types decoded), fan duty with automatic and zero-fan modes, a 2-bit throttle level and a 2-bit chip ID. The driver ungates clocks by clearing two clock-gate registers when a client opens the device and gates them again on the last close. Interrupt signaling needs firmware `0.12` or later. The command-queue handshake looks like a firmware mailbox (inferred).

## Program execution

A `.mxq` file holds metadata, tensor descriptors, DDR blobs and relocations: `0xFF4C` weights, `0xFF44` post-MAC parameters, `0xFF48` lookup and depthwise records, `0xFF40` instructions and the `0xFF14` IMEM bootstrap ([container format](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/container-format.md)).

Load:

1. Allocate DDR per bank and patch relocations: `MOVI` immediates for the low 32 bits, DMA bank fields for the 4 GiB bank.
2. Copy blobs into DDR in chunks of at most 64 MiB.
3. Write the 128-byte bootstrap into each target core's IMEM.

Each inference:

1. Quantize the input on the host and scatter it into the padded device layout (channels padded to 64, rows padded to the DMA width), then DMA it into the DDR input arena.
2. Write the RMI words over BAR4.
3. Lock cores and start the dispatch core: a local core in Single mode, the global core of each used cluster otherwise.
4. On first start the bootstrap copies the program from DDR into IMEM in 4 KiB chunks and jumps to word 1; later starts skip the copy. Older public files ship a 320-byte bootstrap that overwrites itself and has to be rewritten before every run.
5. The program primes the engines (two dummy MAC cycles, one VEC and one SFU cycle), then per layer loads weights into B0 or B1, parameters and activations, runs `MAC_EXEC`, lets the output stage write INT8 into activation SRAM and stores results to DDR through DMA unit 5. Scoreboard tokens order every step.
6. The epilogue rings the doorbell; the host waits on the done toggle, reads the output by DMA and dequantizes it.

## Instruction set

Instructions are 64-bit little-endian words `(lo, hi)` with the opcode in `hi[31:24]`. There are 64 scalar 32-bit registers (`r0` reads zero) and a byte-addressed program counter. Status is from the compiler's main branch.

| Opcode | Name | Status |
| --- | --- | --- |
| `0x04`, `0x05`, `0x06` | Scoreboard first, middle, last: `lo = SIGNAL << 16 \| WAIT`, channel in `hi[23:20]` | Bit-exact probes |
| `0x08` | `SRAM_08` region tracker | Bit-exact probes |
| `0x0C` | 2-D strided DMA with source and destination bank fields; also `DMA_SYNC` | Bit-exact probes |
| `0x10..0x13` | `MAC_EXEC`: ten 5-bit register operands, 8-bit mode flags | Bit-exact for linear and 1x1 layers |
| `0x14` | VEC | Opcode known |
| `0x18` | SFU | Opcode known |
| `0x20`, `0x24` | Load immediate, load immediate pair | Bit-exact probes |
| `0x2C`, `0x2E` | Register moves | Bit-exact probes |
| `0x30`, `0x32` | Address generation, loops | Opcode known |
| `0x48`, `0x4C`, `0x4D`, `0x50` | Scalar ALU | Add and shifts bit-exact |
| `0x54`, `0x56` | Parameter fetch setup | Opcode known |
| `0x68` | Branch; `0x6800_0040_0000_0000` is a stall | Bit-exact probes |
| `0x6A`, `0x6B` | Branch if equal, branch if less | Bit-exact probes |
| `0x6C` | Fence | Bit-exact probes |
| `0x70` | Control or barrier | Opcode known |
| `0x7C` | Halt | Bit-exact probes |

`MAC_EXEC` register operands carry the parameter SRAM line, output rows, K tiles in this pass, K progress, output tile index, total K, the weight SRAM offset with a precision flag (`offset << 10` for INT8, `offset << 11 | 0x4000` for 4-bit), kernel and padding configuration, and an activation-width setting. Mode flags: `0x00` linear, `0x01` ReLU, `0x20` engine init. The [ISA reference](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/isa.md) has the bit layouts.

### Probe results on a compiler development branch

The compiler branch [`feat/isa-truth-global4-mixed-v2`](https://github.com/XylolabsInc/aries-open-compiler/blob/feat/isa-truth-global4-mixed-v2/docs/isa.md) records silicon probes not yet merged into `main` (28 of 29 probes ran without a hang):

- 2-bit weights through `offset << 12 | 0x8000`, four output channels per byte, bit-exact on single and multi-tile GEMM.
- 3x3 stride-1 convolution through the padding and kernel operands, bit-exact.
- `MAC_EXEC` flag `0x03` with a 640-byte `0xFF44` record carrying a 4 x 16 piecewise-linear activation table; halves round toward positive infinity.
- VEC modes for strided copy, max and average pooling and 3x3 depthwise convolution; SFU modes for clearing SRAM, table evaluation and a three-stage normalization pipeline.
- Register-sourced scoreboard words (`0x00`, `0x02`), multiply, subtract and AND in the ALU, `0x70` as the cluster barrier between a global core and its local cores, and `0x77` as the control opcode.
- Global4 and Global8 dispatch: the global core loads local IMEMs in 4 KiB pages, broadcasts RMI, starts each local core, exchanges barriers (Global8 adds barriers between the two clusters) and rings the cluster doorbell.

## Data layout and requantization

| Item | Layout |
| --- | --- |
| INT8 weights | `[OC/64, IC/64, KH, KW, 64_ic, 64_oc]`, 4,096 B per 64 x 64 tile |
| 4-bit weights | 2,048 B per tile; byte `ic * 32 + c` holds output channel `2c` in the low nibble and `2c + 1` in the high nibble |
| Linear layers, IC >= 128 | K tiles interleaved even/odd inside 32-tile super-chunks; pass A reads even tiles from activation bank A, pass B odd tiles from bank B |
| Activations | Channel-last, channels padded to 64; multi-token LLM tensors use `[C/64, seq, 64]` |
| Boundary FP16 | `dtype 0x8003` tensors are IEEE binary16, flat or 64-channel tiled |

Weights are symmetric per output channel. Activations are per-tensor INT8 with an optional INT8 zero point. Each group of 64 output channels has a 512-byte `0xFF44` record:

| Bytes | Content |
| --- | --- |
| 0 to 191 | 24-bit signed bias, three byte planes |
| 192 to 319 | Q0.16 multiplier for non-negative accumulators |
| 320 to 447 | Q0.16 multiplier for negative accumulators |
| 448 to 479 | 4-bit shift per channel, two per byte |
| 496 | Per-tile base shift, stored as minimum shift + 23 |

The output stage computes `y = sat8(round(acc * m / 2^(b496 + nib - 7)))`, where `acc` starts from the bias and `m` is chosen by the sign of `acc`. Separate multipliers for positive and negative accumulators let the output stage apply a leaky slope during requantization (inferred); plain ReLU uses `MAC_EXEC` flag `0x01`. The host simulator rounds halves away from zero and matched silicon on every GEMM probe and on 14 real LLM projections; accumulator width and saturation corner cases are open. Lookup tables in `0xFF48` implement non-linear activations, 256 entries in public CNN files; Mobilint states that GELU and SiLU use lookup tables.

## Core modes

| Mode | Definition | Lock and start |
| --- | --- | --- |
| Single | Each local core runs independent requests; up to 8 at once | One local core; start it |
| Multi | Batch of 4 per cluster, coordinated by the global core | One cluster; start its global core |
| Global4 | One input split across the 4 local cores of a cluster | One cluster; start its global core |
| Global8 | One input split across all 8 local cores | Both clusters; start both global cores |

Models compiled with Mobilint compiler versions before 1.4 do not copy RMI words from the global core to local cores, so the runtime writes every local RMI SRAM itself.

## LLM execution

Public Mobilint LLM bundles ship one `decoder.mxq` that keeps attention, normalization, RoPE, the KV cache and the LM head on the NPU. The host tokenizes, looks up embeddings, reads logits back and samples.

- KV cache: two INT8 buffers per layer in DDR, sized for 16,384 tokens (for example 96 MiB on Qwen2.5-0.5B, 896 MiB on Qwen3-1.7B).
- Program variants: one weight set, several instruction streams chosen per step by new rows `S` and cached prefix `P`: decode for `S <= 1`, 128-row prefill with cache bounds at 4,096, 8,192 and 12,288 tokens, and larger 256 or 512-row prefill variants.
- Per step the host writes `seq_len` and `cache_end = P + S` into the global core's RMI SRAM.
- Llama-3.1-8B needs 7,550.8 MiB of DDR and spans banks 0 and 1 through per-bank relocation.

Our compiler's LLM path (`mxcc compile-llm`) emits one GEMM program per projection or fused group and keeps RMSNorm, RoPE, SwiGLU and attention on the host. Activations are scaled per token: the host divides each token by its largest magnitude before the projection and multiplies the output back, which works because the projections have no bias.

## Measured characteristics

All rows: firmware `1.2.8`, `aries-open-driver` `a1bfa28` for the open stack, IOMMU in DMA mode, AMD Ryzen 5 9600X host, batch 1 unless marked; full tables and the official-stack catalog in [npu-benchmarks][nb].

Vision, 224 x 224 INT8, open runtime vs `qbruntime 1.6.0` on the same card; every row matched 200 of 200 images bit for bit:

| Model | Mode | Open (inferences per s) | Official (inferences per s) | One request in flight (ms) | Card power (W) |
| --- | --- | ---: | ---: | ---: | ---: |
| AlexNet | Single | 1,027.5 | 1,023.3 | 1.59 | 25.55 |
| ResNet50.tv1 | Single | 1,976.2 | 1,990.5 | 1.61 | 27.65 |
| ResNet50.tv1 | Global4 | 1,356.9 | 1,389.3 | 1.28 | 25.15 |
| ResNet50.tv1 | Global8 | 862.0 | 889.4 | 1.19 | 22.04 |
| MobileNet_V2 | Single | 9,834.1 | 10,253.9 | 0.63 | 25.89 |
| MobileNet_V2 | Global4 | 5,103.8 | 5,461.0 | 0.41 | 21.87 |
| MobileNet_V2 | Global8 | 2,832.2 | 3,059.8 | 0.40 | 19.73 |

Card power is the driver's total-rail reading under the official stack. Throughput columns are aggregate inferences per second from `aries-rt bench` and `qbruntime`; the latency column is one synchronous call through the C ABI.

LLM decode, greedy:

| Model | Stack and mode | Resident DDR (MiB) | Decode (tokens per s) |
| --- | --- | ---: | ---: |
| Qwen2.5-0.5B-Instruct | open runtime, Global8 | 1,628.0 | 137.84 |
| Qwen2.5-0.5B-Instruct | open runtime, Single | 489.1 | 119.63 |
| Llama-3.2-1B-Instruct | open runtime, Global8 | 3,420.4 | 72.18 |
| Llama-3.1-8B-Instruct | open runtime, Global8 | 7,550.8 | 13.92 |
| Llama-3.1-8B-Instruct | official, batch 16 | - | 85.71 |
| A.X-3.1-Light, 4-bit weights | `mxcc`, 1 core | 3,483.25 | 11.87 |
| A.X-3.1-Light, 4-bit weights | `mxcc`, 4 cores fused | 3,497.31 | 14.70 |
| A.X-3.1-Light, 4-bit weights | `mxcc`, 8 cores fused | 3,521.31 | 14.51 |
| A.X-3.1-Light, 8-bit weights | `mxcc`, 8 cores fused | 6,593.31 | 8.37 |

What these numbers say about the hardware (inferred):

1. Batch-1 decode is limited by DDR reads. Our bundles read every weight once per token, and resident bytes divided by NPU time per token give about 45 GB per second for one local core and 55 to 59 GB per second for four to eight cores, 82 to 88% of the 66.7 GB per second figure. Going from 4 to 8 cores adds nothing (14.70 against 14.51 tokens per second).
2. The vendor bundles agree: on the official stack, decode rate times parameter count stays near 110 billion parameters per second for Llama-3.1-8B, Qwen2.5-7B and Qwen3-8B, about 55 GB per second if bodies are 4-bit and heads 8-bit.
3. Weight-heavy CNNs hit the same limit in Single mode: AlexNet moves about 63 GB per second of INT8 weights and ResNet-50 about 51, while MobileNetV2 stays far below. ResNet-50 reaches 40% of eight times its one-request rate, MobileNetV2 77%.
4. Batching hides the limit: official batch-16 decode is about 6 times batch 1 on Llama-3.1-8B and Qwen2.5-0.5B, so the MAC arrays have headroom at batch 1.
5. The second cluster buys little latency on small CNNs: Global4 to Global8 moves MobileNetV2 from 0.41 to 0.40 ms and ResNet-50 from 1.28 to 1.19 ms.
6. Card power exceeds the 25 W TDP figure in some vision runs (27.65 W on ResNet50 in Single mode, up to 29.74 W in the official catalog); LLM rows in the official catalog draw 20.9 to 24.9 W.

## Open questions

1. Physical MAC array shape and split between the two MAC engines; 4-bit and 2-bit throughput relative to INT8; whether global cores compute.
2. Capacities of activation, weight, parameter, LUT, IMEM and RMI SRAM and of cluster L2.
3. How instruction streams of several MB in public files are paged through IMEM.
4. Accumulator width and saturation behavior.
5. Real address width (36 bits observed), and whether bank field 1 is chip-wide or cluster-relative when a global core uses it.
6. Whether index 0xB in the on-chip window is a broadcast alias.
7. DDR interleaving and any bank-to-cluster affinity; exact LPDDR4X speed and bus width.
8. What flips the done toggle, what the command-queue value means, and what runs on the on-card CPU.
9. Why host DMA into L2 SRAM is refused.
10. How cores convert FP16 boundary tensors, and the encoding of 16-bit activations.
11. Whether Multi-mode benchmark figures count one image or a batch of four per call.
12. Whether the function exposes MSI-X or only multi-message MSI.

## References

- Mobilint, MLA100 PCIe card: https://www.mobilint.com/products/aries/mla100-pcie-card
- Mobilint, ARIES: https://www.mobilint.com/products/aries
- Mobilint, MLA100 MXM: https://www.mobilint.com/products/aries/mla100-mxm
- Mobilint ARIES documentation: https://docs.mobilint.com/aries/en/latest/
- Mobilint ARIES documentation, Core Mode: https://docs.mobilint.com/aries/en/latest/core-mode/
- Exhibitor listing with memory bandwidth: https://www.singaporetechnologyweek.com/exhibitor-products/premises-ai-inference-accelerator
- MLA100 MXM launch, eight cores: https://embeddedvisionsummit.com/?p=25628
- SEMIFIVE, ARIES mass production on 14 nm: https://design-reuse.com/news/55977/semifive-14nm-ai-inference-soc-platform.html
- SEMIFIVE 14 nm AI inference platform: https://www.semiconductor-digest.com/?p=26287
- "Mobilint's ARIES: Chip for Edge AI", ICCE-Asia 2023: https://ieeexplore.ieee.org/document/10326331
- Our measurements: [npu-benchmarks][nb]
- Our code: [aries-open-driver](https://github.com/XylolabsInc/aries-open-driver), [aries-open-runtime](https://github.com/XylolabsInc/aries-open-runtime), [aries-open-compiler](https://github.com/XylolabsInc/aries-open-compiler)

[nb]: https://github.com/XylolabsInc/npu-benchmarks/blob/main/docs/mobilint-mla100.md

## License

Apache-2.0, like the rest of this repository.

Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
