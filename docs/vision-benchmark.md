<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# MLA100 vision benchmark reference

The quick start is in [bench/README.md](../bench/README.md).

## Adapters and scope

Each run measures one stack (`ours` or `official`) at batch 1 with one request in flight and writes one CSV.

- Official adapter: imports `qbruntime` from `mobilint-qb-runtime` ([PyPI](https://pypi.org/project/mobilint-qb-runtime/)). `single` follows Mobilint's public [classification example](https://github.com/mobilint/mblt-sdk-tutorial/blob/ba6246c875a09a5ca47f95143f7f0cc044482145/runtime/python/image_classification/inference_mxq.py); `multi`, `global4`, and `global8` require `--official-config`.
- Open adapter: calls `libaries_open_rt` C ABI and requests each mode explicitly. The C ABI returns only the first output, so a model must have one input and one output.

## Inputs and manifest contract

Use the same card, models, labels, tensors, postprocessor, warm-up and iteration count for both stacks, on an idle host.

1. Model manifest: copy `bench/examples/models.json` and update paths (relative to the JSON unless absolute). Record real `compiler_version`, `compiler_git`, and official `source` (`mobilint/<repo>` + HF revision). Use `paths: {"single": "...", "global8": "..."}` and optional `by_mode` for per-mode MXQs and metadata. Optional `sha256` is matched before device open.
2. ImageNet labels: UTF-8 `filename class_id` lines (`0-999`), all 1,000 classes required. Sorts filenames per class and takes the first five (5,000-image subset).
3. COCO annotations: `instances_val2017.json`. Selects the first 500 images by ascending numeric image ID.
4. Prepared tensors: write raw LE float32 C-order `[1, ...]` (`len == prod(input_shape)`) to `<tensor-root>/<tensor_set>/foo/bar.JPEG.f32`, or pass `--image-root` with `--preprocess /path/to/preprocessor.py:function` (`(image_path, sample, model) -> LE float32 bytes`; file hash joins the contract).
5. Official `uint8` inputs: set `official.input_dtype` to `uint8`. Pre-timing conversion accepts only exact integer floats in `[0, 255]`; `official.input_shape` may omit batch or reshape without reordering elements.

Classification outputs must be one flat logits tensor (provide `class_ids` in output order if it differs from ImageNet IDs). For detection, `--postprocess /path/to/file.py:function` takes `(outputs, sample, model)` (`outputs = [flat_floats]`, `sample.image_id` = COCO ID) and returns dicts with `category_id`, `score`, and original-pixel `bbox: [x, y, width, height]`. `bench/examples/detection_postprocess.py:decode` fits only pre-decoded, NMS-filtered 6-value rows with COCO IDs. Record all postprocess parameters in the manifest (the report hashes the plugin file, not external files it reads).

## Timing, accuracy, and telemetry

The first tensor is prepared once. Warm-up runs first, then N synchronous calls are timed with `perf_counter_ns` (inference + adapter call only; loading, preprocessing, decoding, accuracy, and `hwmon` stay outside timing). The CSV reports median latency (ms) and `FPS = 1000 / median_ms`.

After timing, the deterministic subset runs for accuracy: ImageNet top-1/top-5 or COCO bbox mAP (`IoU 0.50:0.05:0.95`, 101 recall points, all areas, max 100 detections/image/category, skipping categories without non-crowd positives). Installed `pycocotools` is preferred; the stdlib fallback covers this aggregate only (no segmentation, keypoints, or area breakdowns).

If the selected BDF exposes one `hwmon`, the runner samples `temp*_input` (mC, prefers `bus`) and `power*_input` (uW, prefers `total`) after each timed call and records medians (`--hwmon` selects when multiple exist). Missing readings stay blank.

`bench report` refuses duplicate rows and refuses ratios when BDF, dataset, prepared-tensor SHA-256, contract hash, batch, in-flight count, warm-up, or iteration count differ.

## Multi-mode and detection commands

These use the variables from the [bench/README.md](../bench/README.md) quick start. Official runs in `multi`, `global4` or `global8` need `--official-config` pointing to a `factory(qbruntime_module, mode) -> model_config` function.

```sh
python3 -m bench run \
  --models "$MODELS" --stack ours \
  --mode multi --mode global4 --mode global8 \
  --tensor-root "$TENSORS" --imagenet-labels "$IMAGENET_LABELS" \
  --library "$HOME/.local/lib/libaries_open_rt.so" \
  --device /dev/aries0 --pci-bdf "$BDF" \
  --driver aries-open-driver --driver-version "$(modinfo -F version aries_open)" \
  --driver-git "$(git -C driver rev-parse HEAD)" \
  --runtime-git "$(git -C runtime rev-parse HEAD)" \
  --warmup 20 --iterations 100 --output ours-other-modes.csv

# After switching to Mobilint's driver
"$OFFICIAL_PYTHON" -m bench run \
  --models "$MODELS" --stack official \
  --mode multi --mode global4 --mode global8 \
  --official-config /path/to/mode-config.py:factory \
  --tensor-root "$TENSORS" --imagenet-labels "$IMAGENET_LABELS" \
  --device-index 0 --pci-bdf "$BDF" \
  --driver official --driver-version "$(modinfo -F version aries)" \
  --warmup 20 --iterations 100 --output official-other-modes.csv

python3 -m bench report ours-other-modes.csv official-other-modes.csv --output other-modes.md
```

For COCO detection, pass `--coco-annotations` and a `--postprocess` decoder instead of `--imagenet-labels`:

```sh
python3 -m bench run \
  --models /path/to/detection-models.json --stack ours --mode single \
  --tensor-root /path/to/prepared-detection-tensors \
  --coco-annotations /path/to/instances_val2017.json \
  --postprocess /path/to/decoder.py:decode \
  --library "$HOME/.local/lib/libaries_open_rt.so" \
  --device /dev/aries0 --pci-bdf "$BDF" \
  --driver aries-open-driver --driver-version "$(modinfo -F version aries_open)" \
  --warmup 20 --iterations 100 --output ours-coco-single.csv
```

Run the official stack with the same detection arguments plus `--device-index 0`, then compare the two CSVs with `bench report`. A manifest that mixes classification and detection models takes both dataset flags. CSV and report output paths must not already exist.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
