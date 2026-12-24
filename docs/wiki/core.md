<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# ARIES NPU core

Each of the eight cores in [ARIES](README.md) has three compute engines, a DMA (direct memory access) engine, a control unit and its own scratchpad memory. [1]

[![Block diagram of one NPU core: control unit, matrix unit with feeders, MAC array and aggregator, tensor manipulation engine, vector engine, core scratchpad and three DMA units](figures/aries-core.png)](figures/aries-core.svg)

*After Figs. 17.3.2 and 17.3.7c and the text of [1].*

## Engines

| Unit | Function [1] |
| --- | --- |
| Tensor Compute Engine (TCE) | Matrix multiplication and convolution |
| Tensor Manipulation Engine (TME) | Reshaping, layout changes, gather and scatter |
| Vector Compute Engine (VCE) | Elementwise work, depthwise convolution, pooling, nonlinear functions, top-k, type conversion |
| DMA engine | Reads weights, reads activations and writes activations, in three independent units |
| Control unit (CU) | Fetches, decodes and dispatches commands |

The engines work at the same time. Events set by the compiler and a scoreboard in the core keep their work in order. [1]

## Matrix unit

The TCE keeps the weights in place while activations stream past. [1]

| Part | Function [1] |
| --- | --- |
| Vector feeder | Streams activations into the array |
| Matrix feeder | Streams weights and expands compressed ones |
| MAC array | 4,096 multipliers |
| Aggregator | Adds up in 30-bit integers, rescales and applies the activation function |
| Partial-sum buffer | Holds unfinished sums |

Functions such as GELU and SiLU are approximated by straight segments, with more segments where the curve bends strongly. [1]

## References

1. D. Shin et al., "ARIES and REGULUS", ISSCC 2026, paper 17.3, pp. 302-304. [DOI 10.1109/ISSCC49663.2026.11409083](https://doi.org/10.1109/ISSCC49663.2026.11409083)

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
