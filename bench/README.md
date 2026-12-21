<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# MLA100 vision benchmark

`bench` measures ImageNet classification or COCO detection models on one
MLA100 card with this stack (`--stack ours`, through `libaries_open_rt`) or
with Mobilint's `qbruntime` (`--stack official`), at batch 1 with one request
in flight. Each run writes a CSV with median latency, FPS (`1000 / median_ms`),
top-1 and top-5 accuracy or COCO box mAP, card temperature and power, and
hashes of every input. `bench report` turns two CSVs into a Markdown
comparison.

The harness does not install packages, download or compile models, switch
drivers or prepare images. The manifest format, preprocessing contract,
metric rules and the multi-mode and COCO commands are in
[docs/vision-benchmark.md](https://github.com/XylolabsInc/aries-open-suite/blob/main/docs/vision-benchmark.md).

## Requirements

- An MLA100 on Linux. The open stack and the official stack need their own
  drivers on the same PCI address, so you switch drivers between the two runs.
- For `--stack ours`: Python 3 (standard library only) and
  `libaries_open_rt.so`, which `./scripts/install.sh --with-ffi` installs to
  `~/.local/lib`.
- For `--stack official`: a Python environment with Mobilint's `qbruntime`
  and NumPy.
- A model manifest (start from `bench/examples/models.json`), the ImageNet
  validation labels and images prepared as raw float32 tensors.

## Compare both stacks in `single` mode

Run from the suite root.

```sh
export MODELS=/path/to/models.json
export TENSORS=/path/to/prepared-tensors
export IMAGENET_LABELS=/path/to/imagenet-val-labels.txt
export BDF=0000:01:00.0
export OFFICIAL_PYTHON=/path/to/python-with-qbruntime

# With aries-open-driver loaded
python3 -m bench run \
  --models "$MODELS" --stack ours --mode single \
  --tensor-root "$TENSORS" --imagenet-labels "$IMAGENET_LABELS" \
  --library "$HOME/.local/lib/libaries_open_rt.so" \
  --device /dev/aries0 --pci-bdf "$BDF" \
  --driver aries-open-driver --driver-version "$(modinfo -F version aries_open)" \
  --driver-git "$(git -C driver rev-parse HEAD)" \
  --runtime-git "$(git -C runtime rev-parse HEAD)" \
  --warmup 20 --iterations 100 --output ours-single.csv

# After switching to Mobilint's driver
"$OFFICIAL_PYTHON" -m bench run \
  --models "$MODELS" --stack official --mode single \
  --tensor-root "$TENSORS" --imagenet-labels "$IMAGENET_LABELS" \
  --device-index 0 --pci-bdf "$BDF" \
  --driver official --driver-version "$(modinfo -F version aries)" \
  --warmup 20 --iterations 100 --output official-single.csv

python3 -m bench report ours-single.csv official-single.csv --output comparison.md
```

`--driver` and `--driver-version` are labels recorded in the CSV. Output files
must not exist yet.

## Tests

The unit tests need no card:

```sh
python3 -m unittest discover -s bench/tests -t . -v
```

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
