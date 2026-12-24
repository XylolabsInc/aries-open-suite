<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# ARIES open-stack glossary

| Term | Meaning |
| --- | --- |
| `A8`, `A16` | 8-bit or 16-bit input activations. `W4A16` means 4-bit weights and 16-bit activations. |
| `BAR` | Base address register, a window of the card's memory on the PCIe bus. |
| `CpuSim` | The runtime's CPU simulator (`--cpu-sim`). It runs `.mxqpack` files without a card. |
| `GCU`, global core | Global Control Unit of a cluster. It synchronizes the four local cores. |
| `Global4`, `Global8` | Core modes that split one input over 4 or 8 cores. |
| Host ops | Operators of a `.mxqpack` that run on the CPU. |
| `hwmon` | Linux interface through which the driver reports temperature, voltage, current and power. |
| Local core | One of the eight NPU cores. |
| `MLA100` | Mobilint's PCIe card with one ARIES chip. |
| `Multi` | Core mode in which the four cores of a cluster run a batch of 4. |
| `.mxq` | Compiled ARIES model. The runtime reads versions 7 and 8. |
| `.mxqpack` | Bundle written by `mxcc`: `.mxq` programs, host tensors, tokenizer and settings. |
| `O8`, `O16` | 8-bit or 16-bit outputs of an NPU layer. |
| Quarantine | Driver state after a DMA stop that could not be confirmed. DMA stays off until the card is reset. |
| `SBR` | PCI secondary bus reset, which recovers a card that a driver reload doesn't. |
| `Single` | Core mode in which each core runs its own job. |
| `TTFT` | Time from the prompt to the first generated token, without model load. |
| `W2`, `W4`, `W6`, `W8` | Weight width in bits. See [Number formats](wiki/number-formats.md). |

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
