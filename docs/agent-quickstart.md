<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# Set up aries-open-suite with a coding agent

```sh
claude "Set up https://github.com/XylolabsInc/aries-open-suite by following its docs/agent-quickstart.md"
```

Start it in an empty folder. Codex and other coding agents take the same text.

## For the agent

- Ask the user before you use sudo, install or load a driver, or open a card.
- Read [README.md](../README.md) and [AGENTS.md](../AGENTS.md) first. The steps below clone the repository themselves; git may warn that the release tag "is not a commit", which is harmless.
- Run the prerequisite checks. If something is missing, tell the user and ask before you install it. If not, carry on without asking. Skip everything marked "needs the device" unless the user wants to use a card.
- Follow [Steps](#steps) with the release they name, as far as the smoke test. Clone the release with its submodules. Stop there; the rest of the page is for later requests. The last output line should be:

  ```text
  mxcc quickstart PASS (linear)
  ```

- Show the user the real output, say whether it matches, and list what you installed and where.

## What to ask for next

- "Compile a small ONNX model and run it on the host simulator."
- "Run make doctor and explain what is missing before I can use my card."

Building and the smoke test need no card and no root. Installing the driver needs both.

## Steps

The runtime and compiler build and run on the host without a card. Check the
host:

```sh
uname -s                  # Linux or Darwin (the driver needs Linux 5.15 to 7.0)
rustc --version           # rustc 1.98.0 or newer (compiler/Cargo.toml; the runtime needs 1.89)
command -v git make cc    # three paths
df -Pk . | awk 'NR==2 {print ($4 >= 3145728) ? "disk-ok" : "need 3 GiB"}'   # disk-ok
cat /sys/module/aries_open/version   # needs the device: 1.15.0-open2 once the driver is loaded
```

Clone release `v0.2.2` with its pinned submodules and build `aries-rt` and
`mxcc` into a fresh prefix:

```sh
git clone --branch v0.2.2 --depth 1 --recurse-submodules --shallow-submodules https://github.com/XylolabsInc/aries-open-suite.git
cd aries-open-suite
git submodule status      # compiler, driver and runtime; no line starts with - or +
prefix=$(mktemp -d "${TMPDIR:-/tmp}/aries-open-suite.XXXXXX")
./scripts/install.sh --prefix "$prefix" --skip-test   # prints aries-open-suite installed under <prefix>/bin (aries-rt, mxcc).
"$prefix/bin/aries-rt" --version   # aries-rt 0.3.0 and the commit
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
[AGENTS.md](../AGENTS.md) maps the repository. To compile an ONNX model to a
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
[driver README](https://github.com/XylolabsInc/aries-open-driver)).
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
