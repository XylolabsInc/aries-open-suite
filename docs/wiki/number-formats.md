<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# ARIES number formats

[ARIES](README.md) computes with integers. Mobilint lists weights of 1, 2, 3, 4 and 8 bits and activations of 8 and 16 bits. [1]

[`mxcc`](https://github.com/XylolabsInc/aries-open-compiler) packs weights in four widths:

| Weights | Bytes per 4,096 weights |
| ---: | ---: |
| 8 bits | 4,096 |
| 6 bits | 3,072 |
| 4 bits | 2,048 |
| 2 bits | 1,024 |

A 6-bit matrix is stored as a 4-bit and a 2-bit matrix, and the NPU adds both products into the same sum. It needs 16-bit input activations.

`mxcc compile-llm --bits` sets the width for a whole language model, and `--bits-map` sets it per layer and projection:

```json
{"rules": [{"layers": "*", "role": "gate_up_proj", "bits": 6}]}
```

`--act-bits 16 --out-bits 16` selects 16-bit activations. The [compiler's quantization page](https://github.com/XylolabsInc/aries-open-compiler/blob/main/docs/quantization.md) covers the quantizers and the search for mixed widths.

When a language model decodes for one user, the weights are read from card memory for every token, so narrower weights decode faster.

## References

1. D. Shin et al., "ARIES and REGULUS", ISSCC 2026, paper 17.3, pp. 302-304. [DOI 10.1109/ISSCC49663.2026.11409083](https://doi.org/10.1109/ISSCC49663.2026.11409083)

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
