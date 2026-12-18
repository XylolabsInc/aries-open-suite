<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# MLA100 vision benchmark

Compares `aries-open-runtime` (`libaries_open_rt`) against official `qbruntime` on the same MLA100 card at batch 1 with one synchronous request in flight. Each run writes a CSV with latency, FPS (`1000 / median_ms`), ImageNet top-1/top-5 or COCO bbox mAP, `hwmon` temperature/power medians, and artifact hashes.

Full manifest schema, preprocessing/postprocessing contracts, metric rules, and multi-mode/COCO commands live in [docs/vision-benchmark.md](https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/vision-benchmark.md).

## Quick start (`single` mode)

Initialize suite submodules first. The open path uses Python stdlib only; official runs require `qbruntime` and NumPy. Copy `bench/examples/models.json` and point it at your `.f32` tensors and MXQ files.

```sh
export MODELS=/path/to/models.json
export TENSORS=/path/to/prepared-tensors
export IMAGENET_LABELS=/path/to/imagenet-val-labels.txt
export BDF=0000:01:00.0
export OPEN_DEVICE=/dev/aries0
export OFFICIAL_INDEX=0
export OPEN_PYTHON=python3
export OFFICIAL_PYTHON=/path/to/python-with-qbruntime
export OPEN_DRIVER_VERSION=unknown
export OFFICIAL_DRIVER_VERSION=unknown

# Build libaries_open_rt.so
CARGO_TARGET_DIR=/tmp/suite-bench-runtime-target \
  cargo build --offline --release --manifest-path runtime/Cargo.toml -p aries-ffi

# Open stack
PYTHONDONTWRITEBYTECODE=1 "$OPEN_PYTHON" -m bench run \
  --models "$MODELS" --stack ours --mode single \
  --tensor-root "$TENSORS" --imagenet-labels "$IMAGENET_LABELS" \
  --library /tmp/suite-bench-runtime-target/release/libaries_open_rt.so \
  --device "$OPEN_DEVICE" --pci-bdf "$BDF" \
  --driver aries-open-driver --driver-version "$OPEN_DRIVER_VERSION" \
  --driver-git "$(git -C driver rev-parse HEAD)" \
  --runtime-git "$(git -C runtime rev-parse HEAD)" \
  --warmup 20 --iterations 100 --output ours-single.csv

# Switch to the official driver on the same BDF, then run official stack
PYTHONDONTWRITEBYTECODE=1 "$OFFICIAL_PYTHON" -m bench run \
  --models "$MODELS" --stack official --mode single \
  --tensor-root "$TENSORS" --imagenet-labels "$IMAGENET_LABELS" \
  --device-index "$OFFICIAL_INDEX" --pci-bdf "$BDF" \
  --driver official --driver-version "$OFFICIAL_DRIVER_VERSION" \
  --warmup 20 --iterations 100 --output official-single.csv

# Generate paired comparison report
PYTHONDONTWRITEBYTECODE=1 "$OPEN_PYTHON" -m bench report \
  ours-single.csv official-single.csv --output comparison.md
```

## Hardware-free tests

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s bench/tests -t . -v
```

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
