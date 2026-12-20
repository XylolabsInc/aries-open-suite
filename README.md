<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/xylolabs-lockup-dark.svg">
    <img src="assets/xylolabs-lockup.svg" alt="Xylolabs" width="360">
  </picture>
</p>

<h1 align="center">aries-open-suite</h1>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-555555" alt="Apache-2.0 license"></a>
  <img src="https://img.shields.io/badge/language-Rust-007ec6" alt="Language Rust">
  <a href="https://huggingface.co/collections/Xylolabs/mobilint-npu-6b21e5f45f42de7cebea5038"><img src="https://img.shields.io/badge/Hugging%20Face-collection-ffbf00" alt="Hugging Face collection"></a>
  <a href="https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/README.md"><img src="https://img.shields.io/badge/docs-read-007ec6" alt="Documentation"></a>
</p>

Compile ONNX models with `mxcc` and run them with `aries-rt` on Mobilint ARIES
(MLA100). The Linux x86_64 installer verifies both release archives, installs the
binaries in `~/.local/bin`, and runs the mock self-test and a compiler check.
Use Bash with `curl`, `tar`, `gzip`, `install` and either `sha256sum` or `shasum`.

```bash
(set -o pipefail && curl -fsSL https://raw.githubusercontent.com/XylolabsInc/aries-open-suite/main/scripts/install.sh | bash -s -- --prebuilt) &&
export PATH="$HOME/.local/bin:$PATH" &&
aries-rt info --mock --json
```

The JSON should report `"backend": "mock-aries-mla100"`. For a source build
with pinned versions, see [Quickstart for agents](#quickstart-for-agents).

[Hugging Face collection](https://huggingface.co/collections/Xylolabs/mobilint-npu-6b21e5f45f42de7cebea5038) · [Xylolabs](https://xylolabs.com)

## Submodules

| Path | Repository | Role | License |
| --- | --- | --- | --- |
| `driver/` | [aries-open-driver](https://github.com/XylolabsInc/aries-open-driver) | Linux PCIe kernel module (`aries_open.ko`, derived from Mobilint `aries-driver 1.15` + `FAST_ABI v1`, `hwmon`, DKMS; C) | GPL-2.0-only |
| `runtime/` | [aries-open-runtime](https://github.com/XylolabsInc/aries-open-runtime) | Pure-Rust `.mxq` v7/v8 and `.mxqpack` (`MXQP` v1/v2) runtime (`aries-rt` CLI, `libaries_open_rt` C ABI, mock device) | Apache-2.0 |
| `compiler/` | [aries-open-compiler](https://github.com/XylolabsInc/aries-open-compiler) | ONNX-to-MXQ and LLM compiler (`mxcc`), 64-bit ARIES ISA codec, INT8/INT4 quantizers, host simulator (Rust) | Apache-2.0 |

## Quickstart for agents

Use Git, Bash, GNU Make, a C toolchain and Rust 1.98+ with Cargo.
Run in a directory where Git can create a fresh checkout.

```sh
git clone --recurse-submodules https://github.com/XylolabsInc/aries-open-suite.git && cd aries-open-suite &&
./scripts/install.sh --prefix "$HOME/.local" --skip-test &&
PATH="$HOME/.local/bin:$PATH" make quickstart
```

The final command runs `aries-rt selftest --mock`, then compiles a generated
ONNX model and checks its simulated output against FP32. Expect
`ALL SELFTEST CHECKS PASSED`, `mxcc quickstart PASS (linear)` and exit 0.
Stop on any nonzero exit. No driver, card or model download is required.

`test -c /dev/aries0` reports whether the first device node exists (0 present,
1 absent). The smoke test always uses the mock. `make doctor` prints a status
report even when tools are missing. See [AGENTS.md](AGENTS.md) for other targets.

## Run on an MLA100

From the source checkout on Linux, follow the
[driver setup](https://github.com/XylolabsInc/aries-open-driver#install-and-start)
for matching headers and DKMS. Once all clients have stopped, run
`make install-driver`. With access to `/dev/aries0` and curl or the `hf` CLI,
download and run the default Qwen3-1.7B pack.

```sh
export PATH="$HOME/.local/bin:$PATH" &&
aries-rt info && aries-rt selftest &&
./runtime/scripts/run-hf.sh --prompt "Hello" --max-tokens 64
```

For an ONNX input, see the [compiler examples](https://github.com/XylolabsInc/aries-open-compiler).

## Kernel Hub

The packages under [hub/](hub/README.md) are published to the Hugging Face [Kernel Hub](https://huggingface.co/docs/kernels):

| Package | Hub repository | Purpose |
| --- | --- | --- |
| [`hub/aries-gemm/`](hub/aries-gemm/CARD.md) | [`Xylolabs/gemm-Mobilint-ARIES`](https://huggingface.co/kernels/Xylolabs/gemm-Mobilint-ARIES) | INT8/INT4 GEMM `.mxq` v7/v8 compiler, ISA rules 1 to 5 validator, and runner (`mxcc sim` / `aries-rt`) |
| [`hub/aries-fused-mlp/`](hub/aries-fused-mlp/CARD.md) | [`Xylolabs/fused-mlp-Mobilint-ARIES`](https://huggingface.co/kernels/Xylolabs/fused-mlp-Mobilint-ARIES) | Fused 2-layer MLP (`Gemm -> Relu -> Gemm`), `Conv+BN+Act`, and `SwiGLU` compiler and runner |
| [`hub/aries-hadamard-quant/`](hub/aries-hadamard-quant/CARD.md) | [`Xylolabs/hadamard-quant-Mobilint-ARIES`](https://huggingface.co/kernels/Xylolabs/hadamard-quant-Mobilint-ARIES) | Standalone PyTorch block Hadamard rotation (`M=64`/`128`) and A8/A16/W4/O8/O16 quantizers |
| [`hub/aries-onnx-pack/`](hub/aries-onnx-pack/CARD.md) | [`Xylolabs/onnx-pack-Mobilint-ARIES`](https://huggingface.co/kernels/Xylolabs/onnx-pack-Mobilint-ARIES) | Multi-input ONNX-to-`.mxqpack` (`onnx_pack_v1`) compiler, bundle inspector, and runner |
| [`hub/aries-host-simd/`](hub/aries-host-simd/CARD.md) | [Xylolabs/host-simd-Mobilint-ARIES](https://huggingface.co/kernels/Xylolabs/host-simd-Mobilint-ARIES) | Native CPU math, FWHT, grouped-query decode, and the Gated DeltaNet step |

## Documentation

- [docs/README.md](https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/README.md): full topic map across all four ARIES repositories.
- [bench/README.md](bench/README.md) and [docs/vision-benchmark.md](https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/vision-benchmark.md): reproducible vision benchmark harness comparing open and official stacks on the same card.

## License

Suite `Makefile`, scripts, and docs: [Apache-2.0](LICENSE) ([NOTICE](NOTICE)). Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. Submodules keep their own licenses (`driver/` GPL-2.0-only; `runtime/` and `compiler/` Apache-2.0).

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
