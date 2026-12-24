<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# ARIES

**ARIES** is a neural processing unit (NPU) from the Korean company Mobilint, with eight cores in two clusters. [1] It is sold on PCIe cards and modules, listed in [Mobilint's products and documents](../mobilint-documents.md). The open driver, runtime and compiler run on the MLA100 PCIe card.

| ARIES | |
| --- | --- |
| Designer | Mobilint |
| SoC platform | SEMIFIVE 14 nm AI Inference SoC Platform [4] |
| Manufacturer, process | Samsung Foundry, 14 nm FinFET [1] [4] |
| Die area | 181.11 mm² [1] |
| NPU cores | 8, in 2 clusters of 4 [1] |
| Multipliers | 4,096 per core, 32,768 in total [1] |
| Peak compute | 80 TOPS INT8 [1] [2] |
| NPU clock | 1.25 GHz [1] [2] |
| Shared on-chip memory | 32 MiB, 16 MiB per cluster [1] |
| Control CPU | four SiFive U74 cores (RISC-V) [1] [6] |
| Memory | LPDDR4X, four 32-bit channels at 4,266 MT/s [3], up to 32 GB [1] |
| Memory bandwidth, peak | 68.3 GB/s, calculated from [3] |
| Host interface | PCIe 4.0 x8 [2] |
| Power | 25 W thermal design power (TDP) on the MLA100 [2] |

[![Block diagram of the ARIES chip: two clusters with four NPU cores, a Global Control Unit and 16 MiB of shared scratchpad each, joined by the network on chip, with PCIe, four LPDDR4X channels and, as a separate block, the RISC-V control CPU](figures/aries-chip.png)](figures/aries-chip.svg)

*Main blocks of ARIES, after [1], [2] and [3]. Links outside the NPU are simplified.*

## Pages

| Page | Contents |
| --- | --- |
| [NPU core](core.md) | Compute engines and matrix unit |
| [Number formats](number-formats.md) | Weight and activation widths, and how to choose them in `mxcc` |
| [Performance](performance.md) | Speed, power and temperature of the MLA100 |

## Clusters and core modes

Each cluster has a Global Control Unit (GCU). It synchronizes the four cores, splits weights and activations between them, and runs broadcast, all-gather and reduce-scatter transfers. A network on chip joins the two clusters. [1]

Mobilint's documentation calls the NPU cores *local cores* and the GCU the *global core*. A program uses one of four core modes: [5]

| Core mode | Cores | Use |
| --- | ---: | --- |
| `Single` | 1 | up to eight independent jobs |
| `Multi` | 4 for a batch of 4 | batches on one cluster |
| `Global4` | 4 | one input split over a cluster |
| `Global8` | 8 | one input split over both clusters |

## Die

[![Floorplan of ARIES to scale: NPU clusters left and right, shared scratchpad and network on chip between them, LPDDR4X at the edges, PCIe, RISC-V and peripherals below them](figures/aries-floorplan.png)](figures/aries-floorplan.svg)

*Areas read from the die photo in D. Shin et al., ISSCC 2026, paper 17.3, Fig. 17.3.7a, [DOI 10.1109/ISSCC49663.2026.11409083](https://doi.org/10.1109/ISSCC49663.2026.11409083). The reading error is up to 6 %. Redrawn.*

## References

1. D. Shin et al., "ARIES and REGULUS: A Unified and Scalable Hardware-Software Co-Designed NPU SoC Family for On-Device and On-Premises Multimodal Inference", ISSCC 2026, paper 17.3, pp. 302-304. [DOI 10.1109/ISSCC49663.2026.11409083](https://doi.org/10.1109/ISSCC49663.2026.11409083)
2. Mobilint, [MLA100 PCIe Card User Guide v3.1](https://docs.mobilint.com/manuals/mla100-pcie-card/Mobilint_MLA100_User_Guide_v3.1_EN.pdf)
3. Oh et al., "Mobilint's ARIES: Chip for Edge AI", ICCE-Asia 2023. [DOI 10.1109/ICCE-Asia59966.2023.10326331](https://doi.org/10.1109/ICCE-Asia59966.2023.10326331)
4. SEMIFIVE, [Mass production of the 14nm AI Inference SoC Platform based product](https://semifive.com/company/newsroom/press-releases/semifive-starts-mass-production-of-its-14nm-ai-inference-soc-platform-based-product/), 2024-03-27
5. Mobilint, [Core Mode](https://docs.mobilint.com/aries/en/latest/core-mode/)
6. SEMIFIVE, [AI Inference SoC Platform product brief](https://semifive.com/wp-content/uploads/2022/07/Product-brief-AI-Inference-SoC-platform-vF.pdf), 2022

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
