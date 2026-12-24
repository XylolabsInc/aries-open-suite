<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# Mobilint's products and documents

## Products and user guides

| Product | Chip | Peak compute | Memory | Connection | TDP |
| --- | --- | --- | --- | --- | --- |
| [MLA100 PCIe card](https://docs.mobilint.com/manuals/mla100-pcie-card/Mobilint_MLA100_User_Guide_v3.1_EN.pdf) | ARIES | 80 TOPS INT8 | 16 or 32 GB LPDDR4X | PCIe 4.0 x8 | 25 W |
| [MLA100 MXM](https://www.mobilint.com/aries/mla100-mxm) | ARIES | 80 TOPS INT8 | 16 or 32 GB LPDDR4X | PCIe 4.0 x8 | 25 W |
| [MLA10 M.2](https://docs.mobilint.com/manuals/mla10-m2/Mobilint_MLA10_M.2_User_Guide_v2_EN.pdf) | ARIES | 80 TOPS INT4 | 4, 8 or 16 GB LPDDR4X | PCIe 4.0 x4, M.2 | about 10 W |
| MLA400 PCIe card, [active](https://docs.mobilint.com/manuals/mla400-pcie-card-active/Mobilint_MLA400_User_Guide_v2.1_EN.pdf) or [passive](https://docs.mobilint.com/manuals/mla400-pcie-card-passive-slim/Mobilint_MLA400_Passive_Slim_User_Guide_v2.1_EN.pdf) | 4 x ARIES | 320 TOPS INT8 | 64 GB LPDDR4X | PCIe 5.0 x16 | 135 W |
| [MLX-A1 edge box](https://docs.mobilint.com/manuals/mlx-a1-edge-ai-box/Mobilint_MLX-A1_User_Guide_v2.1_EN.pdf) | ARIES on an MXM module, Intel Core i5 host | 80 TOPS INT8 | 32 GB DDR5 in the host | 2.5 GbE, USB, HDMI | 70 W |
| [MLD-R1 USB stick](https://docs.mobilint.com/manuals/mld-r1-ai-usb/Mobilint_MLD-R1_User_Guide_v2.1_EN.pdf) | REGULUS | 10 TOPS INT8 | 8 GB LPDDR4X | USB 3.1 Type-C | 3.5 to 4 W |
| [REGULUS evaluation kit](https://docs.mobilint.com/manuals/regulus-ai-evk/Mobilint_REGULUS_EVK_User_Guide_v2_EN.pdf) | REGULUS | 20 TOPS INT4 | up to 8 GB LPDDR4X | Ethernet, MIPI | 8 W |

## Papers

- D. Shin et al., "ARIES and REGULUS: A Unified and Scalable Hardware-Software Co-Designed NPU SoC Family for On-Device and On-Premises Multimodal Inference", ISSCC 2026, paper 17.3, pp. 302-304. [DOI 10.1109/ISSCC49663.2026.11409083](https://doi.org/10.1109/ISSCC49663.2026.11409083)
- Oh et al., "Mobilint's ARIES: Chip for Edge AI", ICCE-Asia 2023. [DOI 10.1109/ICCE-Asia59966.2023.10326331](https://doi.org/10.1109/ICCE-Asia59966.2023.10326331)

## Software manuals

| Manual | Contents |
| --- | --- |
| [qb Compiler](https://docs.mobilint.com/compiler/en/latest/) | Model conversion, quantization, LLM presets |
| [qb Runtime](https://docs.mobilint.com/runtime/en/latest/) | C++ and Python inference |
| [ARIES](https://docs.mobilint.com/aries/en/latest/) | Driver and firmware installation, core modes |
| [REGULUS](https://docs.mobilint.com/regulus/en/latest/) | Board support, cameras, DSP |

[docs.mobilint.com/llms.txt](https://docs.mobilint.com/llms.txt) lists the manuals for language models.

## Public repositories

| Repository | Contents |
| --- | --- |
| [mblt-sdk-tutorial](https://github.com/mobilint/mblt-sdk-tutorial) | Compiler and runtime tutorials |
| [transformers-mblt](https://github.com/mobilint/transformers-mblt) | Hugging Face `transformers` integration |
| [vllm-mblt](https://github.com/mobilint/vllm-mblt) | vLLM plugin |
| [mblt-tracker](https://github.com/mobilint/mblt-tracker) | Power, utilization and temperature logging |
| [regulus-dsp-examples](https://github.com/mobilint/regulus-dsp-examples), [regulus-hardware-examples](https://github.com/mobilint/regulus-hardware-examples) | REGULUS examples |
| [mobilint on Hugging Face](https://huggingface.co/mobilint) | Compiled models |

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
