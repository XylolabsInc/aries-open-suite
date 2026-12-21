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

## Requirements

- Git, Bash, Rust 1.98 or newer and a C compiler. The runtime and compiler
  build on Linux and macOS and can run everything on the host without a card.
- For the card: an MLA100 in a Linux host (kernel 5.15 to 7.0) with the
  running kernel's headers, `dkms` and `make`. See the
  [driver README](https://github.com/XylolabsInc/aries-open-driver#requirements).

## Install

```sh
git clone --recurse-submodules https://github.com/XylolabsInc/aries-open-suite.git
cd aries-open-suite
./scripts/install.sh
export PATH="$HOME/.local/bin:$PATH"
```

`install.sh` builds `aries-rt` and `mxcc`, copies them to `~/.local/bin`, then
runs the runtime's mock self-test and the compiler's smoke test. The last
lines of the tests are `ALL SELFTEST CHECKS PASSED.` and
`mxcc quickstart PASS (linear)`. Options:

- `--prefix DIR` installs under `DIR` instead of `~/.local`.
- `--with-driver` also installs the driver (runs `sudo bash driver/install.sh`).
- `--with-ffi` also installs `libaries_open_rt` and its header.
- `--skip-test` skips both tests.
- `--prebuilt` downloads the Linux x86-64 binaries from the latest GitHub
  releases instead of building. Those releases (v0.1.0, 2026-12-18) are older
  than the pinned submodules and lack newer commands such as `pack-onnx`.

On a host with the card, install the driver once all programs using the card
have stopped, then add yourself to the `render` group and log in again:

```sh
make install-driver
sudo usermod -aG render "$USER"
```

## First run

Without a card, compile a test ONNX model and run it on the host simulator:

```sh
mxcc testgen conv -o conv.onnx
mxcc compile-onnx-pack conv.onnx -o conv.mxqpack
aries-rt pack-onnx conv.mxqpack --cpu-sim
```

On a host with the card, check the device, then download a Qwen3-1.7B bundle
(2.4 GB) from Hugging Face and generate text:

```sh
aries-rt info
aries-rt selftest
./runtime/scripts/run-hf.sh --prompt "Hello" --max-tokens 64
```

The [runtime README](https://github.com/XylolabsInc/aries-open-runtime#run-a-model)
covers other models and commands, and the
[compiler README](https://github.com/XylolabsInc/aries-open-compiler#compile-an-onnx-model-for-the-card)
covers compiling your own ONNX models and LLMs.

## Make targets

| Target | Effect |
| --- | --- |
| `make init` | Check out the submodules |
| `make install` | Build and install `aries-rt` and `mxcc` (`PREFIX`, default `~/.local`) |
| `make install-driver` | Install the driver with DKMS and load it (uses `sudo`) |
| `make quickstart` | Run the mock self-test and the compiler smoke test |
| `make doctor` | Print toolchain, binary, driver and device status |
| `make test` | Run the runtime and compiler test suites |
| `make check` | Run Clippy on both workspaces |
| `make update` | Move the submodules to their latest `main` |

`make help` lists the rest.

## Quickstart for agents

With Git, Bash, Make, Rust 1.98+ and a C compiler, build into a fresh prefix
and run both smoke tests. No driver, card or download is needed.

```sh
git clone --recurse-submodules https://github.com/XylolabsInc/aries-open-suite.git && cd aries-open-suite &&
prefix=$(mktemp -d "${TMPDIR:-/tmp}/aries-open-suite.XXXXXX") &&
./scripts/install.sh --prefix "$prefix" --skip-test &&
PATH="$prefix/bin:$PATH" make quickstart
```

Expect exit 0, `ALL SELFTEST CHECKS PASSED.` and
`mxcc quickstart PASS (linear)`. Stop on any other exit.
`test -c /dev/aries0` exits 0 only when the first device node exists.
`make doctor` prints a status report even when tools are missing. See
[AGENTS.md](AGENTS.md) for the repository layout.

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
- [docs/architecture.md](https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/architecture.md) and
  stack fits together, and what is known about the ARIES hardware.
  protocols and measured results.
- [docs/troubleshooting.md](https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/troubleshooting.md): common failures across
  the stack.
- [bench/README.md](bench/README.md): the vision benchmark that compares this
  stack with Mobilint's runtime on the same card.
  in `npu-benchmarks`.

## License

The suite's `Makefile`, scripts and docs are [Apache-2.0](LICENSE)
([NOTICE](NOTICE)). Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. The
submodules keep their own licenses.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
