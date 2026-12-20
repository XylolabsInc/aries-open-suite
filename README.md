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
  <img src="https://img.shields.io/badge/language-Python-007ec6" alt="Language Python">
  <a href="https://huggingface.co/collections/Xylolabs/mobilint-npu-6b21e5f45f42de7cebea5038"><img src="https://img.shields.io/badge/Hugging%20Face-collection-ffbf00" alt="Hugging Face collection"></a>
  <a href="https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/README.md"><img src="https://img.shields.io/badge/docs-read-007ec6" alt="Documentation"></a>
</p>

This workspace pins the Linux driver, Rust runtime, and ONNX compiler for Mobilint ARIES. After [building the suite](#quick-start), run the runtime self-test against the mock device.

```sh
./runtime/target/release/aries-rt selftest --mock
```

[Hugging Face collection](https://huggingface.co/collections/Xylolabs/mobilint-npu-6b21e5f45f42de7cebea5038) · [Xylolabs](https://xylolabs.com)

## Submodules

| Path | Repository | Role | License |
| --- | --- | --- | --- |
| `driver/` | [aries-open-driver](https://github.com/XylolabsInc/aries-open-driver) | Linux PCIe kernel module (`aries_open.ko`, derived from Mobilint `aries-driver 1.15` + `FAST_ABI v1`, `hwmon`, DKMS; C) | GPL-2.0-only |
| `runtime/` | [aries-open-runtime](https://github.com/XylolabsInc/aries-open-runtime) | Pure-Rust `.mxq` v7/v8 and `.mxqpack` (`MXQP` v1/v2) runtime (`aries-rt` CLI, `libaries_open_rt` C ABI, mock device) | Apache-2.0 |
| `compiler/` | [aries-open-compiler](https://github.com/XylolabsInc/aries-open-compiler) | ONNX-to-MXQ and LLM compiler (`mxcc`), 64-bit ARIES ISA codec, INT8/INT4 quantizers, host simulator (Rust) | Apache-2.0 |

## Quick start

Requires Rust 1.98+ for `runtime/` and `compiler/`, and Linux 5.15 through 7.0 kernel headers for `driver/`.

```sh
git clone --recurse-submodules https://github.com/XylolabsInc/aries-open-suite.git && cd aries-open-suite
# Plain clone: make init  |  Pull latest main across submodules: make update
make build && make test

# Build or install Linux PCIe driver (DKMS)
make build-driver     # in-place build
make install-driver   # DKMS install

# Inspect device identity and run self-test (pass --mock without hardware)
./runtime/target/release/aries-rt info
./runtime/target/release/aries-rt selftest

# Compile an ONNX model to .mxq and benchmark on card
./compiler/target/release/mxcc compile model.onnx -o model.mxq --calib calib.npy --weights mse --bits 8 --mode all
./runtime/target/release/aries-rt run model.mxq --mode global4 --iters 20
./runtime/target/release/aries-rt bench model.mxq --mode multi --iters 50 --workers 4
```

## Documentation

- [docs/README.md](https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/README.md): full topic map across all four ARIES repositories.
- [bench/README.md](bench/README.md) and [docs/vision-benchmark.md](https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/vision-benchmark.md): reproducible vision benchmark harness comparing open and official stacks on the same card.

## License

Suite `Makefile`, scripts, and docs: [Apache-2.0](LICENSE) ([NOTICE](NOTICE)). Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. Submodules keep their own licenses (`driver/` GPL-2.0-only; `runtime/` and `compiler/` Apache-2.0).

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
