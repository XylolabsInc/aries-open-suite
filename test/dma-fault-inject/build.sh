#!/usr/bin/env bash
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
# SPDX-License-Identifier: Apache-2.0
#
# Build the DMA fault-injection test from the committed driver/ and runtime/ trees:
# copy both to $WORK, apply the two patches, build the driver without and with
# FAULT_INJECT=1, build the dma_hold example and run it against the mock device.
# The checkout itself is not modified. Arguments are passed to make (KDIR=..., CC=...).
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
suite=$(cd "$here/../.." && pwd)
work=${WORK:-${TMPDIR:-/tmp}/aries-dma-fault-inject}
jobs=${JOBS:-4}
[[ ! -e $work ]] || { echo "$work exists; remove it or set WORK" >&2; exit 1; }

mkdir -p "$work/stock" "$work/driver" "$work/runtime"
git -C "$suite/driver" archive HEAD | tar -x -C "$work/stock"
git -C "$suite/driver" archive HEAD | tar -x -C "$work/driver"
git -C "$suite/runtime" archive HEAD | tar -x -C "$work/runtime"
(cd "$work/driver" && git apply "$here/driver-fault-inject.patch")
(cd "$work/runtime" && git apply "$here/runtime-dma-hold.patch")

srcver() { modinfo -F srcversion "$1/aries_open.ko"; }
make -C "$work/stock" -j "$jobs" "$@"
make -C "$work/driver" -j "$jobs" "$@"
stock=$(srcver "$work/stock")
patched=$(srcver "$work/driver")
[[ $stock == "$patched" ]] || { echo "default build changed: $stock -> $patched" >&2; exit 1; }
echo "default build srcversion $stock (unchanged by the patch)"

make -C "$work/driver" clean "$@" > /dev/null
make -C "$work/driver" -j "$jobs" FAULT_INJECT=1 "$@"
modinfo -p "$work/driver/aries_open.ko" | grep -q '^fail_dma_stops:'
echo "FAULT_INJECT module $work/driver/aries_open.ko srcversion $(srcver "$work/driver")"

target=${CARGO_TARGET_DIR:-$work/runtime/target}
(cd "$work/runtime" && CARGO_TARGET_DIR=$target cargo build --locked --release -j "$jobs" -p aries-rt --example dma_hold)
echo "dma_hold $target/release/examples/dma_hold"
bash "$here/run_dma_hold.sh" "$target/release/examples/dma_hold" --mock
