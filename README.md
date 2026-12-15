<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/xylolabs-lockup-dark.svg">
    <img src="assets/xylolabs-lockup.svg" alt="Xylolabs" width="360">
  </picture>
</p>

<h1 align="center">aries-open-suite</h1>

<p align="center"><b>Open-source Linux driver, Rust runtime, and ONNX-to-MXQ compiler for Mobilint ARIES (MLA100) NPUs</b></p>

<p align="center">
  <img alt="Mobilint ARIES MLA100" src="https://img.shields.io/badge/Mobilint-ARIES%20MLA100-0B4F9C">
  <img alt="Linux 5.15 to 7.0" src="https://img.shields.io/badge/Linux-5.15--7.0-FCC624?logo=linux&amp;logoColor=black">
  <img alt="Rust 2024" src="https://img.shields.io/badge/Rust-2024-B7410E?logo=rust&amp;logoColor=white">
  <img alt="MXQ v7 / v8" src="https://img.shields.io/badge/MXQ-v7%20%2F%20v8-41B9B9">
</p>

One Git repository tying together the three open-source Mobilint ARIES (MLA100) components as Git submodules: the Linux PCIe kernel module, the Rust inference runtime, and the ONNX-to-MXQ compiler. None of them depend on vendor user-space libraries or compiler binaries.

## Submodules

| Path | Repository | Role | Language | License |
| --- | --- | --- | --- | --- |
| `driver/` | [aries-open-driver](https://github.com/XylolabsInc/aries-open-driver) | Linux PCIe kernel module (`aries_open.ko`, derived from Mobilint `aries-driver 1.15` plus Xylolabs hardening and `FAST_ABI v1`), `hwmon` telemetry, DKMS | C | GPL-2.0-only |
| `runtime/` | [aries-open-runtime](https://github.com/XylolabsInc/aries-open-runtime) | Pure-Rust `.mxq` v7/v8 runtime (`aries-rt` CLI, `libaries_open_rt` C ABI, in-process mock device) | Rust | Apache-2.0 |
| `compiler/` | [aries-open-compiler](https://github.com/XylolabsInc/aries-open-compiler) | ONNX-to-MXQ compiler (`mxcc`), 64-bit ARIES disassembler, INT8/INT4 quantizers, host simulator | Rust | Apache-2.0 |

## Quickstart

Clone with all submodules:

```sh
git clone --recurse-submodules https://github.com/XylolabsInc/aries-open-suite.git
cd aries-open-suite
```

If you cloned without `--recurse-submodules`, pull them in with:

```sh
make init
```

Build the Rust runtime and compiler (requires Rust 1.98+):

```sh
make build
make test
```

Install the Linux PCIe kernel driver via DKMS (Linux 5.15 through 7.0 with kernel headers installed):

```sh
make install-driver
```

Or build the kernel module in place without installing:

```sh
make build-driver
```

## Example workflow

```sh
# 1. Inspect device identity and telemetry (pass --mock without hardware)
./runtime/target/release/aries-rt info
./runtime/target/release/aries-rt selftest

# 2. Compile an ONNX model to .mxq
./compiler/target/release/mxcc compile model.onnx -o model.mxq --calib calib.npy --weights mse --bits 8 --mode all

# 3. Run or benchmark a compiled .mxq model
./runtime/target/release/aries-rt run model.mxq --mode global4 --iters 20
./runtime/target/release/aries-rt bench model.mxq --mode multi --iters 50 --workers 4
```

To pull the latest `main` commits across all three submodules:

```sh
make update
```

## Documentation

- [docs/README.md](https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/README.md): full umbrella engineering documentation index across `aries-open-suite`, `aries-open-driver`, `aries-open-runtime`, and `aries-open-compiler`.
- [docs/architecture.md](https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/architecture.md): Mobilint ARIES (MLA100) hardware topology, clocks, LPDDR4X banks, SRAM tiers, and software stack architecture.
- [docs/troubleshooting.md](https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/troubleshooting.md): cross-stack troubleshooting guide covering driver, runtime, compiler, and benchmark harness issues.
- [docs/glossary.md](https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/glossary.md): ARIES hardware, `.mxq`/`.mxqpack`, ISA, quantization, and runtime terminology.
- [bench/README.md](bench/README.md): reproducible single-request vision benchmark harness comparing open and official stacks on the same card.

## Related

- [npu-benchmarks](https://github.com/XylolabsInc/npu-benchmarks): reproducible on-device NPU benchmark scripts and tables.
- [Xylolabs on Hugging Face](https://huggingface.co/Xylolabs): published edge-NPU weights and quantizations.

## License

The suite `Makefile`, scripts, and docs use [Apache-2.0](LICENSE) (see [NOTICE](NOTICE)). Each submodule keeps its own license: `driver/` is GPL-2.0-only, `runtime/` is Apache-2.0, and `compiler/` is Apache-2.0.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
