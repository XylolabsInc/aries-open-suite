#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
# Fail when the runtime's mock driver version stops matching the driver's MODULE_VERSION.
set -euo pipefail

HERE=$(cd -- "$(dirname -- "$0")/.." && pwd)
DRIVER_SRC="$HERE/driver/aries_main.c"
MOCK_SRC="$HERE/runtime/crates/aries-ioctl/src/mock.rs"

for f in "$DRIVER_SRC" "$MOCK_SRC"; do
    [[ -f $f ]] || { echo "Missing $f. Run 'make init' first." >&2; exit 1; }
done

driver=$(sed -n 's/^MODULE_VERSION("\([^"]*\)");.*/\1/p' "$DRIVER_SRC")
mock=$(sed -n 's/^pub const MOCK_DRIVER_VERSION: &str = "\([^"]*\)";.*/\1/p' "$MOCK_SRC" | sort -u)

[[ -n $driver ]] || { echo "No MODULE_VERSION in $DRIVER_SRC" >&2; exit 1; }
[[ -n $mock && $mock != *$'\n'* ]] || { echo "Expected one MOCK_DRIVER_VERSION in $MOCK_SRC, found: ${mock:-none}" >&2; exit 1; }

if [[ $mock != "$driver-mock" ]]; then
    echo "Runtime mock driver version $mock does not match driver MODULE_VERSION $driver (expected $driver-mock)." >&2
    exit 1
fi
echo "Driver $driver and runtime mock $mock match."
