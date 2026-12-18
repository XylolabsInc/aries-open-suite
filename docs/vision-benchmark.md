<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# MLA100 vision benchmark reference

Manifest, preprocessing, postprocessing, metric, and CLI reference for the `bench/` vision harness in `aries-open-suite`. For single-mode quick start, see [bench/README.md](../bench/README.md).

## Adapters and scope

Each run exercises one stack (`ours` or `official`) and writes one CSV at batch 1 with one synchronous request in flight (`multi` is a core mode, not concurrent throughput; LLM token/s and TTFT are out of scope). The harness does not install packages, fetch/compile models, switch drivers, or prepare images.

- Official adapter: imports `qbruntime` from `mobilint-qb-runtime` ([PyPI](https://pypi.org/project/mobilint-qb-runtime/)). `single` follows Mobilint's public [classification example](https://github.com/mobilint/mblt-sdk-tutorial/blob/ba6246c875a09a5ca47f95143f7f0cc044482145/runtime/python/image_classification/inference_mxq.py); `multi`, `global4`, and `global8` require `--official-config`.
- Open adapter: calls `libaries_open_rt` C ABI and requests each mode explicitly. Because the pinned ABI returns only the first output, `aries_open_rt_inspect_mxq` must report 1 input and 1 output (multi-output detectors need a multi-output ABI call).

## Inputs and manifest contract

Run both stacks on the same PCI BDF, model list, labels, prepared tensors, postprocessor, warm-up, and iteration count with no competing workloads.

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

Common environment variables (`MODELS`, `TENSORS`, `IMAGENET_LABELS`, `BDF`, `OPEN_DEVICE`, `OFFICIAL_INDEX`, `OFFICIAL_PYTHON`, `OPEN_PYTHON`, `OPEN_DRIVER_VERSION`, `OFFICIAL_DRIVER_VERSION`) live in [bench/README.md](../bench/README.md).

Multi-mode (`multi`, `global4`, `global8`) official runs require `--official-config` pointing to `factory(qbruntime_module, mode) -> model_config`:

```sh
PYTHONDONTWRITEBYTECODE=1 "$OPEN_PYTHON" -m bench run \
  --models "$MODELS" --stack ours \
  --mode multi --mode global4 --mode global8 \
  --tensor-root "$TENSORS" --imagenet-labels "$IMAGENET_LABELS" \
  --library /tmp/suite-bench-runtime-target/release/libaries_open_rt.so \
  --device "$OPEN_DEVICE" --pci-bdf "$BDF" \
  --driver aries-open-driver --driver-version "$OPEN_DRIVER_VERSION" \
  --driver-git "$(git -C driver rev-parse HEAD)" \
  --runtime-git "$(git -C runtime rev-parse HEAD)" \
  --warmup 20 --iterations 100 --output ours-other-modes.csv

export MODE_FACTORY=/path/to/mode-config.py:factory
PYTHONDONTWRITEBYTECODE=1 "$OFFICIAL_PYTHON" -m bench run \
  --models "$MODELS" --stack official \
  --mode multi --mode global4 --mode global8 \
  --official-config "$MODE_FACTORY" \
  --tensor-root "$TENSORS" --imagenet-labels "$IMAGENET_LABELS" \
  --device-index "$OFFICIAL_INDEX" --pci-bdf "$BDF" \
  --driver official --driver-version "$OFFICIAL_DRIVER_VERSION" \
  --warmup 20 --iterations 100 --output official-other-modes.csv

PYTHONDONTWRITEBYTECODE=1 "$OPEN_PYTHON" -m bench report \
  ours-other-modes.csv official-other-modes.csv --output other-modes.md
```

COCO detection manifest:

```sh
export DETECTION_MODELS=/path/to/detection-models.json
export DETECTION_TENSORS=/path/to/prepared-detection-tensors
export COCO_ANNOTATIONS=/path/to/instances_val2017.json
export DETECTION_DECODER=/path/to/decoder.py:decode

PYTHONDONTWRITEBYTECODE=1 "$OPEN_PYTHON" -m bench run \
  --models "$DETECTION_MODELS" --stack ours --mode single \
  --tensor-root "$DETECTION_TENSORS" --coco-annotations "$COCO_ANNOTATIONS" \
  --postprocess "$DETECTION_DECODER" \
  --library /tmp/suite-bench-runtime-target/release/libaries_open_rt.so \
  --device "$OPEN_DEVICE" --pci-bdf "$BDF" \
  --driver aries-open-driver --driver-version "$OPEN_DRIVER_VERSION" \
  --driver-git "$(git -C driver rev-parse HEAD)" \
  --runtime-git "$(git -C runtime rev-parse HEAD)" \
  --warmup 20 --iterations 100 --output ours-coco-single.csv

# Switch to the official stack on the same BDF first.
PYTHONDONTWRITEBYTECODE=1 "$OFFICIAL_PYTHON" -m bench run \
  --models "$DETECTION_MODELS" --stack official --mode single \
  --tensor-root "$DETECTION_TENSORS" --coco-annotations "$COCO_ANNOTATIONS" \
  --postprocess "$DETECTION_DECODER" \
  --device-index "$OFFICIAL_INDEX" --pci-bdf "$BDF" \
  --driver official --driver-version "$OFFICIAL_DRIVER_VERSION" \
  --warmup 20 --iterations 100 --output official-coco-single.csv

PYTHONDONTWRITEBYTECODE=1 "$OPEN_PYTHON" -m bench report \
  ours-coco-single.csv official-coco-single.csv --output coco-comparison.md
```

Mixed manifests take both dataset flags. CSV and report output paths must not already exist.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
