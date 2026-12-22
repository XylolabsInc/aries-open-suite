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

> The current runtime is [aries-open-runtime v0.2.1](https://github.com/XylolabsInc/aries-open-runtime/releases/tag/v0.2.1), which checks the card addresses in a model file before loading it. Suite release v0.2.1 still builds runtime 0.1.5, which does not; `./scripts/install.sh --prebuilt` installs the current one.

An open software stack for the Mobilint ARIES NPU on the MLA100 card: a Linux
driver, a runtime and a compiler, pinned here as submodules at commits that
work together. This repository also holds the stack-wide docs, a vision
benchmark harness and five Hugging Face Kernel Hub packages.

| Path | Repository | Contents | License |
| --- | --- | --- | --- |
| `driver/` | [aries-open-driver](https://github.com/XylolabsInc/aries-open-driver) | Linux PCIe driver `aries_open.ko`, installed with DKMS | GPL-2.0-only |
| `runtime/` | [aries-open-runtime](https://github.com/XylolabsInc/aries-open-runtime) | `aries-rt` CLI and `libaries_open_rt` C library for `.mxq` and `.mxqpack` models | Apache-2.0 |
| `compiler/` | [aries-open-compiler](https://github.com/XylolabsInc/aries-open-compiler) | `mxcc` compiler for ONNX and LLM checkpoints, with an NPU simulator | Apache-2.0 |

## How to start with agents

Start Claude Code, Codex, Antigravity or another coding agent in an empty folder and paste this:

```text
Set up https://github.com/XylolabsInc/aries-open-suite for me.
1. Read its README.md and AGENTS.md on GitHub first; the quickstart clones the repository itself.
2. Run the prerequisite checks and tell me what is missing before you install anything.
3. Follow "Quickstart (for agents)" in the README with the release it names: clone it with its submodules.
4. Run the smoke test. It should end with:
   mxcc quickstart PASS (linear)
5. Show me the real output, say whether it matches, and list what you installed and where.
Ask me before you use sudo, install or load a driver, or open a card.
```

Then ask for what you need, for example:

- "Compile a small ONNX model and run it on the host simulator."
- "Run make doctor and explain what is missing before I can use my card."

Building and the smoke test need no card and no root. Installing the driver needs both, and the agent asks first. While cloning a release, git may warn that the tag "is not a commit"; that is harmless. [AGENTS.md](AGENTS.md) has the rules for working on the code.

## Quickstart (for agents)

The runtime and compiler build and run on the host without a card. Check the
host:

```sh
uname -s                  # Linux or Darwin (the driver needs Linux 5.15 to 7.0)
rustc --version           # rustc 1.98.0 or newer (compiler/Cargo.toml; the runtime needs 1.89)
command -v git make cc    # three paths
df -Pk . | awk 'NR==2 {print ($4 >= 3145728) ? "disk-ok" : "need 3 GiB"}'   # disk-ok
cat /sys/module/aries_open/version   # needs the device: 1.15.0-open2 once the driver is loaded
```

Clone release `v0.2.1` with its pinned submodules and build `aries-rt` and
`mxcc` into a fresh prefix:

```sh
git clone --branch v0.2.1 --depth 1 --recurse-submodules --shallow-submodules https://github.com/XylolabsInc/aries-open-suite.git
cd aries-open-suite
git submodule status      # compiler, driver and runtime; no line starts with - or +
prefix=$(mktemp -d "${TMPDIR:-/tmp}/aries-open-suite.XXXXXX")
./scripts/install.sh --prefix "$prefix" --skip-test   # prints aries-open-suite installed under <prefix>/bin (aries-rt, mxcc).
"$prefix/bin/aries-rt" --version   # aries-rt 0.1.5
"$prefix/bin/mxcc" --version       # mxcc 0.2.0
```

Smoke test, no device (the runtime's mock self-test, then the compiler's
smoke test):

```sh
PATH="$prefix/bin:$PATH" make quickstart
```

Expect exit 0, `ALL SELFTEST CHECKS PASSED.` and, as the last line,
`mxcc quickstart PASS (linear)`. `make doctor PREFIX="$prefix"` prints the
toolchain, binary, driver and device status, with or without a card.
[AGENTS.md](AGENTS.md) maps the repository. To compile an ONNX model to a
bundle and run it on the host simulator:

```sh
export PATH="$prefix/bin:$PATH"
mxcc testgen conv -o conv.onnx
mxcc compile-onnx-pack conv.onnx -o conv.mxqpack
aries-rt pack-onnx conv.mxqpack --cpu-sim   # first line: PackOnnx synthetic_conv (backend=cpu-sim, ...
```

On a host with the card, stop every program using it, install the driver,
join the `render` group and log in again. The driver build needs the running
kernel's headers and `dkms` (see the
[driver README](https://github.com/XylolabsInc/aries-open-driver#quickstart-for-agents)).
`run-hf.sh` downloads a 2.4 GB Qwen3-1.7B bundle from Hugging Face.

```sh
# needs the device
make install-driver
sudo usermod -aG render "$USER"
aries-rt info
aries-rt selftest
./runtime/scripts/run-hf.sh --prompt "Hello" --max-tokens 64
```

Common failures:

- `error: rustc 1.93.1 is not supported by the following packages:` (any rustc below 1.98) → `rustup update stable`.
- `Missing cargo (install Rust 1.98+ via rustup, or rerun with --prebuilt on Linux x86_64).` → install Rust with rustup, or on Linux x86-64 add `--prebuilt` to `install.sh`.
- `Run 'make init' first so driver/ is checked out.` → the clone missed `--recurse-submodules`; run `make init`.
- `Active client holds /dev/aries0. Stop ARIES clients first.` (needs the device) → stop the processes `sudo fuser /dev/aries*` lists, then rerun `make install-driver`.
- `failed to unpack package` ... `File exists (os error 17)` → two builds share one `CARGO_HOME` on NFS; give each its own `CARGO_HOME`.

Outputs:

- `aries-rt` and `mxcc`: `$prefix/bin/` (`~/.local/bin` without `--prefix`). `--with-ffi` adds `libaries_open_rt` in `$prefix/lib/` and `aries_open_rt.h` in `$prefix/include/`.
- Build trees: `runtime/target/` and `compiler/target/`, or one `$CARGO_TARGET_DIR` for both; about 1.1 GiB in total after the release builds.
- Crate sources: `$CARGO_HOME/registry` (default `~/.cargo`).
- The compiler smoke test works in a `mktemp -d` directory under `$TMPDIR` and deletes it on exit. `make install-driver` copies the driver to `/usr/src/aries-open-driver-1.15.0` for DKMS.

### Slow start (for humans)

The suite pins the [driver](https://github.com/XylolabsInc/aries-open-driver),
[runtime](https://github.com/XylolabsInc/aries-open-runtime) and
[compiler](https://github.com/XylolabsInc/aries-open-compiler) at commits that
work together. You need Git, Make, Rust 1.98 or newer and a C compiler.

1. `git clone --recurse-submodules` checks out all three; `make init` does it
   later.
2. `./scripts/install.sh` builds `aries-rt` and `mxcc` into `~/.local/bin`
   and runs both smoke tests; `--help` lists its options.
3. With the card, `make install-driver` installs the driver with DKMS and
   loads it.

The [runtime README](https://github.com/XylolabsInc/aries-open-runtime#run-a-model)
covers other models; the
[compiler README](https://github.com/XylolabsInc/aries-open-compiler#compile-an-onnx-model-for-the-card)
covers compiling your own.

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
