#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
# One-command bootstrap for aries-open-suite: install aries-rt & mxcc (from prebuilt Linux x86_64
# GitHub Releases or from source), optionally install the Linux PCIe DKMS driver, and run smokes.
set -euo pipefail

SCRIPT_SOURCE="${BASH_SOURCE[0]:-}"
if [[ -n "$SCRIPT_SOURCE" && -f "$SCRIPT_SOURCE" ]]; then
    HERE=$(cd -- "$(dirname -- "$SCRIPT_SOURCE")/.." && pwd)
else
    HERE=""
fi

PREFIX="${PREFIX:-$HOME/.local}"
BIN_DIR="$PREFIX/bin"
PREBUILT=0
WITH_DRIVER=0
WITH_FFI=0
SKIP_TEST=0

usage() {
    cat <<EOF
Usage: install.sh [--prebuilt] [--prefix DIR] [--with-driver] [--with-ffi] [--skip-test]

Options:
  --prebuilt      Download prebuilt Linux x86_64 release tarballs (no Rust toolchain or git clone needed)
  --prefix DIR    Install prefix for aries-rt and mxcc (default: \$HOME/.local)
  --with-driver   Also install aries-open-driver via DKMS and udev (uses sudo; requires checkout)
  --with-ffi      Also build and install libaries_open_rt and header (source build)
  --skip-test     Skip post-install mock self-test and compiler smoke
  -h, --help      Show this help
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --prebuilt) PREBUILT=1; shift ;;
        --prefix)
            PREFIX="${2:?Missing prefix directory}"
            BIN_DIR="$PREFIX/bin"
            shift 2
            ;;
        --with-driver) WITH_DRIVER=1; shift ;;
        --with-ffi) WITH_FFI=1; shift ;;
        --skip-test) SKIP_TEST=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
done

verify_sha256() {
    local sums="$1"
    local file="$2"
    local line
    line=$(grep -E "^[0-9a-fA-F]{64}[[:space:]]+\*?${file}\$" "$sums" || true)
    [[ -n "$line" ]] || { echo "Missing checksum entry for $file in $sums" >&2; exit 1; }
    if command -v sha256sum >/dev/null 2>&1; then
        printf '%s\n' "$line" | sha256sum -c - >/dev/null
    elif command -v shasum >/dev/null 2>&1; then
        printf '%s\n' "$line" | shasum -a 256 -c - >/dev/null
    else
        echo "Missing sha256sum (or shasum) to verify release archive." >&2
        exit 1
    fi
}

TMP_DIRS=()
cleanup() {
    local d
    for d in "${TMP_DIRS[@]:-}"; do
        if [[ -n "$d" && -d "$d" ]]; then
            rm -rf "$d"
        fi
    done
}
trap cleanup EXIT

install_prebuilt_repo() {
    local repo="$1"
    local archive="${repo}-linux-x86_64.tar.gz"
    local bin_name="$2"
    local base_url="https://github.com/XylolabsInc/$repo/releases/latest/download"
    local tmp
    tmp=$(mktemp -d "${TMPDIR:-/tmp}/aries-suite-install.XXXXXX")
    TMP_DIRS+=("$tmp")
    echo "Downloading $base_url/$archive..."
    curl -fsSL "$base_url/$archive" -o "$tmp/$archive"
    curl -fsSL "$base_url/SHA256SUMS.txt" -o "$tmp/SHA256SUMS.txt"
    (cd "$tmp" && verify_sha256 SHA256SUMS.txt "$archive")
    tar -xzf "$tmp/$archive" -C "$tmp"
    mkdir -p "$BIN_DIR"
    install -m 0755 "$tmp/$bin_name" "$BIN_DIR/$bin_name"
    echo "Installed prebuilt: $BIN_DIR/$bin_name"
}

if [[ $PREBUILT -eq 1 ]]; then
    if [[ $WITH_FFI -eq 1 ]]; then
        echo "--with-ffi requires a source build from a git checkout (omit --prebuilt)." >&2
        exit 2
    fi
    if [[ "$(uname -s)-$(uname -m)" != "Linux-x86_64" ]]; then
        echo "Prebuilt tarballs ship for Linux x86_64 only. Build from source on $(uname -s)-$(uname -m)." >&2
        exit 1
    fi
    for cmd in curl tar; do
        command -v "$cmd" >/dev/null 2>&1 || { echo "Missing $cmd." >&2; exit 1; }
    done
    install_prebuilt_repo aries-open-runtime aries-rt
    install_prebuilt_repo aries-open-compiler mxcc

    if [[ $WITH_DRIVER -eq 1 ]]; then
        if [[ -n "$HERE" && -f "$HERE/driver/install.sh" ]]; then
            sudo bash "$HERE/driver/install.sh"
        else
            echo "--with-driver requires a local checkout. Clone https://github.com/XylolabsInc/aries-open-driver and run sudo ./install.sh." >&2
            exit 1
        fi
    fi

    if [[ $SKIP_TEST -eq 0 ]]; then
        "$BIN_DIR/aries-rt" selftest --mock
        WORK=$(mktemp -d "${TMPDIR:-/tmp}/mxcc-smoke.XXXXXX")
        TMP_DIRS+=("$WORK")
        "$BIN_DIR/mxcc" testgen linear -o "$WORK/model.onnx"
        "$BIN_DIR/mxcc" compile "$WORK/model.onnx" -o "$WORK/model.mxq" --weights mse --bits 8 --mode single
        "$BIN_DIR/mxcc" validate "$WORK/model.mxq"
        "$BIN_DIR/mxcc" check "$WORK/model.onnx" "$WORK/model.mxq" --samples 4 --min-cosine 0.99
    fi
else
    if [[ -z "$HERE" || ! -f "$HERE/Makefile" ]]; then
        echo "No local checkout detected. Pass --prebuilt for a zero-toolchain Linux x86_64 install, or clone https://github.com/XylolabsInc/aries-open-suite first." >&2
        exit 1
    fi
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
        MXCC="$BIN_DIR/mxcc" bash "$HERE/compiler/scripts/quickstart.sh" linear
    fi
fi

echo ""
echo "aries-open-suite installed under $BIN_DIR (aries-rt, mxcc)."
case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *) echo "Add to PATH: export PATH=\"$BIN_DIR:\$PATH\"" ;;
esac
echo "Next steps:"
echo "  aries-rt info --mock          # or drop --mock on a host with /dev/aries0"
echo "  ./runtime/scripts/run-hf.sh --prompt \"Hello\" --max-tokens 64"
