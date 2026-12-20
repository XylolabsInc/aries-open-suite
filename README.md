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

This workspace pins the Linux driver, Rust runtime (`aries-rt`), and ONNX/LLM compiler (`mxcc`) for Mobilint ARIES (MLA100). Install prebuilt Linux `x86_64` binaries (`aries-rt` + `mxcc`) in one command (no Rust toolchain or clone needed):

```sh
curl -fsSL https://raw.githubusercontent.com/XylolabsInc/aries-open-suite/main/scripts/install.sh | bash -s -- --prebuilt
```

Or clone and build the full stack from source:

```sh
git clone --recurse-submodules https://github.com/XylolabsInc/aries-open-suite.git && cd aries-open-suite
./scripts/install.sh                          # add --with-driver on Linux hosts with an MLA100 card
./runtime/scripts/run-hf.sh --prompt "Hello"  # add --mock or --cpu-sim without hardware
```

[Hugging Face collection](https://huggingface.co/collections/Xylolabs/mobilint-npu-6b21e5f45f42de7cebea5038) · [Xylolabs](https://xylolabs.com)

## Submodules

| Path | Repository | Role | License |
| --- | --- | --- | --- |
| `driver/` | [aries-open-driver](https://github.com/XylolabsInc/aries-open-driver) | Linux PCIe kernel module (`aries_open.ko`, derived from Mobilint `aries-driver 1.15` + `FAST_ABI v1`, `hwmon`, DKMS; C) | GPL-2.0-only |
| `runtime/` | [aries-open-runtime](https://github.com/XylolabsInc/aries-open-runtime) | Pure-Rust `.mxq` v7/v8 and `.mxqpack` (`MXQP` v1/v2) runtime (`aries-rt` CLI, `libaries_open_rt` C ABI, mock device) | Apache-2.0 |
| `compiler/` | [aries-open-compiler](https://github.com/XylolabsInc/aries-open-compiler) | ONNX-to-MXQ and LLM compiler (`mxcc`), 64-bit ARIES ISA codec, INT8/INT4 quantizers, host simulator (Rust) | Apache-2.0 |

## Install, start, and run

Prebuilt Linux `x86_64` installs (`--prebuilt`) need no Rust toolchain. Source builds require Rust 1.98+ for `runtime/` and `compiler/`, and Linux 5.15 through 7.0 kernel headers plus `dkms` for `driver/`.

```sh
# 1. Install aries-rt and mxcc into ~/.local/bin (add --prebuilt to skip compiling Rust)
./scripts/install.sh
export PATH="$HOME/.local/bin:$PATH"

# 2. Optional: install Linux PCIe DKMS driver and udev rule on MLA100 hosts
make install-driver

# 3. Verify toolchain, device status, mock runtime, and compiler pipeline
make doctor
make quickstart

# 4. Run a published HF LLM pack or compile your own ONNX model
./runtime/scripts/run-hf.sh --prompt "Hello" --max-tokens 64
mxcc compile model.onnx -o model.mxq --calib calib.npy --weights mse --bits 8 --mode all
aries-rt run model.mxq --mode global4 --iters 20
```

## Quickstart for Agents

Non-interactive full-stack setup and verification sequence (see [AGENTS.md](AGENTS.md)):

```sh
# Bootstrap, install, and verify without hardware
git submodule update --init --recursive
./scripts/install.sh
make doctor
make test
make check

# Machine-readable device and bundle checks (omit --mock on /dev/aries0)
aries-rt info --mock --json
aries-rt selftest --mock
./compiler/scripts/quickstart.sh linear
```

- Check `make doctor` and `fuser /dev/aries*` before any driver reload or hardware inference job; only one process may hold `/dev/aries0` at a time.
- Validate every new compiler output off-device (`mxcc validate`, `mxcc check`, `aries-rt pack-llm --cpu-sim`) before running on silicon.
- After pushing commits to `driver/`, `runtime/`, or `compiler/`, fast-forward and sign the matching submodule pointer here (`git commit -S`).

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
