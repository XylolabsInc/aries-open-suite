<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# AGENTS.md

Guide for automated agents working across `aries-open-suite`.

## Workspace map

- `driver/`: `aries-open-driver` Linux PCIe DKMS module (`aries_open.ko`); see `driver/AGENTS.md`.
- `runtime/`: `aries-open-runtime` Rust runtime (`aries-rt`, `libaries_open_rt`); see `runtime/AGENTS.md`.
- `compiler/`: `aries-open-compiler` ONNX/LLM compiler (`mxcc`, `mxcc-sim`); see `compiler/AGENTS.md`.
- `scripts/install.sh`, `Makefile`: one-command bootstrap, `make doctor`, `make quickstart`, `make test`, `make check`.
- `bench/`, `docs/`: vision benchmark harness and full documentation map (`docs/README.md`).

## Standard commands

```sh
./scripts/install.sh             # init submodules, build/install aries-rt & mxcc, run mock + compiler smoke
make install-driver              # DKMS driver + udev install on Linux MLA100 hosts (requires sudo)
make doctor                      # non-destructive environment, binary, driver, and mock check
make test && make check          # full release test suite and clippy across runtime and compiler
```

## Operational rules

- Verify changes off-device first (`aries-rt selftest --mock`, `aries-rt pack-llm --cpu-sim`, `mxcc validate`, `mxcc check`).
- Check `fuser /dev/aries*` before any driver reload or hardware run; never run concurrent clients on `/dev/aries0`.
- When pushing a child repo (`driver/`, `runtime/`, or `compiler/`), update and sign the submodule pointer commit in `aries-open-suite` immediately (`git commit -S`).
