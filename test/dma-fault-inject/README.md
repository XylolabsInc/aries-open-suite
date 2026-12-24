<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# DMA fault-injection test

Checks that the driver and runtime keep their buffers when a DMA stop cannot be confirmed. A test-only driver build makes one stop report failure, and the `dma_hold` example checks the result. The patches fit the driver and runtime that this repository pins.

## Build

```sh
test/dma-fault-inject/build.sh
```

The script copies `driver/` and `runtime/` to `$WORK` (default `/tmp/aries-dma-fault-inject`), applies the two patches there and builds the test module and `dma_hold`. It prints the test module's srcversion and ends with `PASS dma_hold` against the mock device. Arguments go to `make`, for example `KDIR=/lib/modules/<release>/build` for another kernel.

Without `FAULT_INJECT=1` the patched driver builds the original sources, and the script checks that its srcversion is unchanged.

## Run on a card

Use a host you can take offline, with no other program on `/dev/aries0` (`fuser /dev/aries0`).

1. As root, unload the stock module and load `$WORK/driver/aries_open.ko`. `/sys/module/aries_open/parameters/fail_dma_stops` should read `0`.
2. As a regular user who may run `sudo -n /usr/bin/tee` on that parameter:

   ```sh
   FI_SRC=<srcversion from build.sh> \
     test/dma-fault-inject/run_dma_hold.sh "$CARGO_TARGET_DIR/release/examples/dma_hold" --live
   ```

3. As root, run `rmmod aries_open` and load the stock module again.

Expected results:

- The transfer returns `-EIO`, and the driver turns bus mastering off.
- On a second file descriptor, DMA free, DMA registration, and DDR allocation and free return `-EIO`.
- `/sys/class/aries/aries0/dma_hold` still shows the mappings and DDR as held after both descriptors close.
- The run ends with `PASS dma_hold`.
- At `rmmod` the driver resets the PCI function. The kernel log shows `dma_reset_verified=1`, and the held mappings drop to 0. If the reset fails, don't load a driver again before you have power-cycled the host.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
