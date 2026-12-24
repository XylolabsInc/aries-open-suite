<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# ARIES performance

Speed, power and temperature of one MLA100, measured with the open driver, runtime and compiler. [npu-benchmarks](https://github.com/XylolabsInc/npu-benchmarks/blob/main/docs/mobilint-mla100.md) has more models and their accuracy.

## Language models

One user, `Global8` [mode](README.md#clusters-and-core-modes), 16-bit activations, 128-token prompt:

| Model | Weights | Decode | Card power | Energy |
| --- | --- | ---: | ---: | ---: |
| Llama-3.2-1B | 8-bit | 43.58 tokens/s | 24.42 W | 0.560 J/token |
| Llama-3.2-3B | 8-bit | 17.55 tokens/s | 24.79 W | 1.411 J/token |
| Qwen3-4B | 8-bit | 13.95 tokens/s | 24.74 W | 1.771 J/token |
| Llama-3.1-8B | 8-bit | 7.93 tokens/s | 25.22 W | 3.178 J/token |
| Qwen3.8-27B, text part | 4- and 6-bit, head 8-bit | 3.60 tokens/s | 24.78 W | 6.893 J/token |
| Muse-Glimmer-1.5-30B, text part | 4- and 6-bit | 3.73 tokens/s | 25.11 W | 6.742 J/token |

## One token

The runtime runs the projections and the output layer (LM head) on the NPU. Embeddings, attention, normalization and activation functions run on the host CPU. One token of Llama-3.2-1B takes 66 NPU calls: four in each of the 16 layers and two for the LM head.

[![Two timing charts. Top: 16 layers and two LM head calls over 22.9 ms. Bottom: layer 6 with the NPU calls Q, K, V 119 µs, output 86 µs, gate and up 553 µs, down 287 µs, with short PCIe copies and host work between them.](figures/aries-token.png)](figures/aries-token.svg)

*Medians of 61 tokens, measured on the host, with almost no earlier text.*

## Power and temperature

| State of the card | Card power |
| --- | ---: |
| Idle, clocks lowered | 8.0 W |
| Active clocks, no program | 16.5 W |
| Decoding, models above | 24.4 to 25.2 W |
| Matrix multiplication on random 8-bit data, eight cores | 37.6 W |

An idle card takes about 90 ms to wake. With no program running, the NPU was at 40 to 45 °C. Ten minutes of matrix multiplication at 38.1 W brought it to 61.4 °C.

[`aries-rt pack-cores`](https://github.com/XylolabsInc/aries-open-runtime/blob/main/docs/llm-vlm-asr.md#keeping-a-chosen-number-of-cores-busy-pack-cores) keeps a chosen number of cores busy. With the 8-bit LM head of [Qwen3-1.7B W4A16](https://huggingface.co/Xylolabs/Qwen3-1.7B-Mobilint-ARIES/blob/main/w4a16/qwen3_1p7b_w4a16o16_mixedw8_s8.mxqpack), one program per core:

| Running cores | Card power | Programs/s | Card energy per program |
| ---: | ---: | ---: | ---: |
| 0 | 16.58 W | | |
| 1 | 23.34 W | 1,264 | 18.5 mJ |
| 2, one per cluster | 24.67 W | 1,490 | 16.6 mJ |
| 4 | 25.18 W | 1,555 | 16.2 mJ |
| 8 | 25.60 W | 1,601 | 16.0 mJ |

## Scaling over cores

Mobilint's measurements on vision models, relative to one core and read from the plots: [1]

| Cores | Separate inputs: throughput | One shared input: latency |
| ---: | ---: | ---: |
| 4 | 3.7 to 3.8 | 0.44 to 0.52 |
| 8 | 6.9 to 7.4 | 0.30 to 0.34 |

## Host transfers

With pinned host memory, 16 MiB blocks move at 14.0 GB/s to the card and 10.2 GB/s back.

## Measurement conditions

| | |
| --- | --- |
| Card | MLA100, 16 GB, firmware 1.2.8 (1.2.9 for Qwen3.8-27B and Muse-Glimmer-1.5-30B) |
| Host | AMD Ryzen 5 9600X (6C/12T), AMD B850, 64 GB (2 x 32 GB) DDR5-5200, 2 TB PCIe 5.0 x4 SSD |
| Link | PCIe 4.0 x8 |
| System | Ubuntu 26.04.1 LTS, Linux 7.0.0-48-generic |
| Decoding | without speculative decoding; power without the first second |
| Power | whole card, read from the card's own sensor |

## References

1. D. Shin et al., "ARIES and REGULUS", ISSCC 2026, paper 17.3, pp. 302-304. [DOI 10.1109/ISSCC49663.2026.11409083](https://doi.org/10.1109/ISSCC49663.2026.11409083)

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
