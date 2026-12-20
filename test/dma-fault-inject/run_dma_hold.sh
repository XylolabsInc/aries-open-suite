#!/usr/bin/env bash
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
# SPDX-License-Identifier: Apache-2.0
# Run as the non-root operator account on the test host, with the FAULT_INJECT driver bound.
# Only the one live arm write needs root. No unload, reset or retry here.
set -euo pipefail

# Read the 16-bit PCI command register on the x86 host. Reject a missing device.
check_bus_master() {
    local stage=$1 expected=$2 raw word master
    raw=$(od -An -tx2 -j4 -N2 /sys/class/aries/aries0/device/config) || return 1
    if [[ ! $raw =~ ^[[:space:]]*([[:xdigit:]]{4})$ ]]; then
        echo "$stage: invalid PCI command register: $raw" >&2
        return 1
    fi
    word=$((16#${BASH_REMATCH[1]}))
    master=$(((word >> 2) & 1))
    if (( word == 0xffff || master != expected )); then
        printf '%s: PCI_COMMAND=0x%04x expected bus_master=%d\n' "$stage" "$word" "$expected" >&2
        return 1
    fi
    printf 'OK %s PCI_COMMAND=0x%04x bus_master=%d\n' "$stage" "$word" "$master"
}

if [[ $# != 2 || ( $2 != --mock && $2 != --live ) ]]; then
    echo "usage: bash run_dma_hold.sh /path/to/dma_hold --mock|--live" >&2
    exit 2
fi
tool=$1
mode=$2
arg=--mock
if [[ $mode == --live ]]; then
    [[ $EUID != 0 ]]
    # The srcversion that build.sh printed for the FAULT_INJECT module.
    : "${FI_SRC:?set FI_SRC to the FAULT_INJECT module srcversion}"
    card=/sys/class/aries/aries0
    module=/sys/module/aries_open
    knob=$module/parameters/fail_dma_stops
    [[ $(readlink -e "$card/device/driver/module") == "$module" ]]
    [[ $(<"$card/device/iommu_group/type") == DMA ]]
    [[ $(<"$module/srcversion") == "$FI_SRC" ]]
    [[ -r $card/dma_hold && $(<"$knob") == 0 ]]
    arg=/dev/aries0
fi

timeout 30s "$tool" "$arg" | (
    ready=0
    stopped=0
    pass=0
    while IFS= read -r line; do
        printf '%s\n' "$line"
        case $line in
            'READY dma_hold warmup=4096 armed=0')
                [[ $ready == 0 ]]
                ready=1
                if [[ $mode == --live ]]; then
                    check_bus_master before-arm 1
                    [[ $(<"$knob") == 0 ]]
                    sudo -n /usr/bin/tee "$knob" <<<1 >/dev/null
                fi
                ;;
            'OK A transfer EIO')
                [[ $ready == 1 && $stopped == 0 ]]
                if [[ $mode == --live ]]; then
                    check_bus_master after-EIO 0
                fi
                stopped=1
                ;;
            'PASS dma_hold')
                [[ $stopped == 1 && $pass == 0 ]]
                pass=1
                ;;
        esac
    done
    [[ $pass == 1 ]]
)
