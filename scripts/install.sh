#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
# One-command bootstrap for aries-open-suite: init submodules, build/install aries-rt & mxcc,
# optionally install the Linux PCIe DKMS driver, and verify with mock self-test.
set -euo pipefail

HERE=$(cd -- "$(dirname -- "$0")/.." && pwd)
PREFIX="${PREFIX:-$HOME/.local}"
WITH_DRIVER=0
WITH_FFI=0
SKIP_TEST=0

usage() {
    cat <<EOF
Usage: $(basename "$0") [--prefix DIR] [--with-driver] [--with-ffi] [--skip-test]

Options:
  --prefix DIR    Install prefix for aries-rt and mxcc (default: \$HOME/.local)
  --with-driver   Also install aries-open-driver via DKMS and udev (uses sudo)
  --with-ffi      Also build and install libaries_open_rt and header
  --skip-test     Skip post-install mock self-test and compiler smoke
  -h, --help      Show this help
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --prefix) PREFIX="${2:?Missing prefix directory}"; shift 2 ;;
        --with-driver) WITH_DRIVER=1; shift ;;
        --with-ffi) WITH_FFI=1; shift ;;
        --skip-test) SKIP_TEST=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
done

if [[ ! -f "$HERE/runtime/Cargo.toml" || ! -f "$HERE/compiler/Cargo.toml" ]]; then
    echo "Initializing submodules..."
    git -C "$HERE" submodule update --init --recursive
fi

RT_FLAGS=(--prefix "$PREFIX")
if [[ $WITH_FFI -eq 1 ]]; then RT_FLAGS+=(--with-ffi); fi
if [[ $SKIP_TEST -eq 1 ]]; then RT_FLAGS+=(--skip-test); fi

bash "$HERE/runtime/scripts/install.sh" "${RT_FLAGS[@]}"
bash "$HERE/compiler/scripts/install.sh" --prefix "$PREFIX"

if [[ $WITH_DRIVER -eq 1 ]]; then
    sudo bash "$HERE/driver/install.sh"
fi

if [[ $SKIP_TEST -eq 0 ]]; then
    MXCC="$PREFIX/bin/mxcc" bash "$HERE/compiler/scripts/quickstart.sh" linear
fi

echo ""
echo "aries-open-suite installed under $PREFIX/bin (aries-rt, mxcc)."
echo "Next steps:"
echo "  aries-rt info --mock          # or drop --mock on a host with /dev/aries0"
echo "  ./runtime/scripts/run-hf.sh --prompt \"Hello\" --max-tokens 64"
