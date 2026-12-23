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

An open software stack for the Mobilint ARIES NPU on the MLA100 card: a Linux
driver, a runtime and a compiler, pinned here as submodules at commits that
work together. This repository also holds the stack-wide docs, a vision
benchmark harness and five Hugging Face Kernel Hub packages.

| Path | Repository | Contents | License |
| --- | --- | --- | --- |
| `driver/` | [aries-open-driver](https://github.com/XylolabsInc/aries-open-driver) | Linux PCIe driver `aries_open.ko`, installed with DKMS | GPL-2.0-only |
| `runtime/` | [aries-open-runtime](https://github.com/XylolabsInc/aries-open-runtime) | `aries-rt` CLI and `libaries_open_rt` C library for `.mxq` and `.mxqpack` models | Apache-2.0 |
| `compiler/` | [aries-open-compiler](https://github.com/XylolabsInc/aries-open-compiler) | `mxcc` compiler for ONNX and LLM checkpoints, with an NPU simulator | Apache-2.0 |

## Quickstart for humans

On Linux x86-64 you need only curl and tar. This installs the runtime (`aries-rt`) and compiler (`mxcc`) in `~/.local/bin` and tests both without a card. Then it compiles a small convolution model and runs it on the host simulator:

```sh
curl -fsSL https://raw.githubusercontent.com/XylolabsInc/aries-open-suite/main/scripts/install.sh | bash -s -- --prebuilt
export PATH="$HOME/.local/bin:$PATH"
mxcc testgen conv -o conv.onnx
mxcc compile-onnx-pack conv.onnx -o conv.mxqpack
aries-rt pack-onnx conv.mxqpack --cpu-sim
```

The installer prints `ALL SELFTEST CHECKS PASSED.` on the way. The last command starts with (the load time varies):

```text
PackOnnx synthetic_conv (backend=cpu-sim, load=18.9 ms, DDR=0.00 MiB)
  NPU subgraphs: 1 | Host ops: 1 | NPU MACs: 0.59M / 0.59M (100.00%)
```

With an MLA100, stop every program that uses the card, then install the driver. It needs `dkms`, a C compiler, make and your kernel's headers:

```sh
git clone --recurse-submodules https://github.com/XylolabsInc/aries-open-suite.git
cd aries-open-suite
lsmod | grep -qw aries && sudo modprobe -r aries   # unloads Mobilint's own driver if it is loaded
make install-driver                                # asks for sudo
sudo usermod -aG render "$USER"
```

Log out and in again, so that you can open the card without root. Then, in the same folder:

```sh
export PATH="$HOME/.local/bin:$PATH"
aries-rt info
./runtime/scripts/run-hf.sh --prompt "Hello" --max-tokens 64   # downloads 2.4 GB
```

In the same clone, `./scripts/install.sh` builds the runtime and compiler from source (Rust 1.98 or newer and a C compiler). The [runtime README](https://github.com/XylolabsInc/aries-open-runtime#run-a-model) covers other models, and the [compiler README](https://github.com/XylolabsInc/aries-open-compiler#compile-an-onnx-model-for-the-card) covers compiling your own.

## Quickstart for agents

Start Claude Code, Codex or another coding agent in an empty folder and paste this:

```text
Set up https://github.com/XylolabsInc/aries-open-suite for me.
Read README.md, AGENTS.md and docs/agent-quickstart.md there first, then follow
docs/agent-quickstart.md. Show me the real output of the smoke test. It should end with:
mxcc quickstart PASS (linear)
Ask me before you use sudo, install a driver or open a card.
```

[docs/agent-quickstart.md](docs/agent-quickstart.md) has the host checks, install steps with fixed versions and fixes for common errors.

## Make targets

| Target | Effect |
| --- | --- |
| `make init` | Check out the submodules |
| `make install` | Build and install `aries-rt` and `mxcc` (`PREFIX`, default `~/.local`) |
| `make install-driver` | Install the driver with DKMS and load it (uses `sudo`) |
| `make quickstart` | Run the mock self-test and the compiler smoke test |
| `make doctor` | Print toolchain, binary, driver and device status |
| `make check-versions` | Check that the runtime's mock driver version matches the driver's `MODULE_VERSION` |
| `make test` | Run `check-versions`, then the runtime and compiler test suites |
| `make check` | Run Clippy on both workspaces |
| `make update` | Move the submodules to their latest `main` |

`make help` lists the rest.

## Measured on the card

LLMs compiled with `mxcc` and run with `aries-rt` on `aries-open-driver`, on one
MLA100 (firmware 1.2.8, PCIe 4.0 x8, AMD Ryzen 5 9600X host). Batch 1, greedy,
all eight cores, prompts of 12 to 128 tokens and 128 generated tokens. Power is
for the whole card, averaged over the decode without its first second.

| Model | Weights and activations | Decode (tok/s) | Card power (W) | Energy (J/token) |
| --- | --- | ---: | ---: | ---: |
| LFM3-1.7B | W8A16 | 30.41 | 24.06 | 0.791 |
| Qwen3-1.7B | W8A16 | 29.69 | 23.92 | 0.806 |
| Qwen3.5-2B | W8A16 | 26.68 | 23.79 | 0.892 |
| Gemma-4-E2B-it | W6A16 | 24.01 | 22.82 | 0.951 |
| MiniCPM5-2B | W8A16 | 22.47 | 23.98 | 1.067 |
| Qwen3.5-4B | W4A16, some layers W8 | 16.35 | 24.03 | 1.470 |

The other models and the 43 openpilot graphs are in
[npu-benchmarks](https://github.com/XylolabsInc/npu-benchmarks/blob/main/docs/mobilint-mla100.md).

## Kernel Hub packages

The packages under [hub/](hub/README.md) are published to the Hugging Face
[Kernel Hub](https://huggingface.co/docs/kernels).

| Package | Hub repository | Contents |
| --- | --- | --- |
| [`hub/aries-gemm/`](hub/aries-gemm/CARD.md) | [`Xylolabs/gemm-Mobilint-ARIES`](https://huggingface.co/kernels/Xylolabs/gemm-Mobilint-ARIES) | INT8 and INT4 GEMM compiler, validator and runner |
| [`hub/aries-fused-mlp/`](hub/aries-fused-mlp/CARD.md) | [`Xylolabs/fused-mlp-Mobilint-ARIES`](https://huggingface.co/kernels/Xylolabs/fused-mlp-Mobilint-ARIES) | Fused MLP, `Conv+BN+Act` and `SwiGLU` compiler and runner |
| [`hub/aries-hadamard-quant/`](hub/aries-hadamard-quant/CARD.md) | [`Xylolabs/hadamard-quant-Mobilint-ARIES`](https://huggingface.co/kernels/Xylolabs/hadamard-quant-Mobilint-ARIES) | PyTorch block Hadamard rotation and A8, A16, W4, O8 and O16 quantizers |
| [`hub/aries-onnx-pack/`](hub/aries-onnx-pack/CARD.md) | [`Xylolabs/onnx-pack-Mobilint-ARIES`](https://huggingface.co/kernels/Xylolabs/onnx-pack-Mobilint-ARIES) | ONNX-to-`.mxqpack` compiler, bundle inspector and runner |
| [`hub/aries-host-simd/`](hub/aries-host-simd/CARD.md) | [`Xylolabs/host-simd-Mobilint-ARIES`](https://huggingface.co/kernels/Xylolabs/host-simd-Mobilint-ARIES) | The runtime's CPU math, FWHT, grouped-query decode and Gated DeltaNet step |

## Documentation

- [docs/README.md](https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/README.md): index of the docs in all four
  repositories.
- [docs/wiki/README.md](https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/wiki/README.md): the ARIES wiki, the chip in short
  articles.
  works, with diagrams.
- [docs/architecture.md](https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/architecture.md) and
  stack fits together, and what is known about the ARIES hardware.
  protocols and measured results.
- [docs/troubleshooting.md](https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/troubleshooting.md): common failures across
  the stack.
- [bench/README.md](bench/README.md): the vision benchmark that compares this
  stack with Mobilint's runtime on the same card.
- [MLA100 measurements](https://github.com/XylolabsInc/npu-benchmarks/blob/main/docs/mobilint-mla100.md)
  in `npu-benchmarks`.

## License

The suite's `Makefile`, scripts and docs are [Apache-2.0](LICENSE)
([NOTICE](NOTICE)). Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. The
submodules keep their own licenses.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
