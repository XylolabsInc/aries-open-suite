# MLA100 vision benchmark

Runs one stack per invocation and writes one CSV for the supplied model/mode list at batch 1 with **one synchronous request in flight** (`multi` is a core mode, not concurrent throughput; no LLM token/s or TTFT). Does not install packages, download or compile models, modify drivers, or prepare images.

The official adapter imports `qbruntime` from `mobilint-qb-runtime` ([PyPI](https://pypi.org/project/mobilint-qb-runtime/)). `single` follows the public [Mobilint classification example](https://github.com/mobilint/mblt-sdk-tutorial/blob/ba6246c875a09a5ca47f95143f7f0cc044482145/runtime/python/image_classification/inference_mxq.py); `multi`, `global4`, and `global8` require an explicit `--official-config` factory. The open adapter calls the `libaries_open_rt` C ABI and requests each mode explicitly; because the pinned ABI returns only the first output, `aries_open_rt_inspect_mxq` must report 1 input and 1 output (multi-output detectors need a multi-output ABI call).

## Inputs and reproducibility

Use the same model list, labels, prepared tensors, postprocessor, warm-up, iteration count, and PCI card (matching BDF) for both runs with no competing workloads. The operator owns driver switching, BDF mapping, and local model metadata (the harness records operator-supplied BDF and build metadata without proving them).

1. Copy `bench/examples/models.json` and edit paths (relative to the JSON unless absolute). The example targets [ResNet-50](https://huggingface.co/mobilint/ResNet50.tv1_in1k) with its published digest; supply an equivalent `mxcc` model for ours. Record actual `compiler_version` and `compiler_git` (`unknown` only when unavailable), plus official `source` (`mobilint/<repo>` and HF revision). Use `paths: {"single": "...", "global8": "..."}` for per-mode MXQs, and optional `by_mode` (`"by_mode": {"single": {"sha256": "...", "compiler_version": "...", "compiler_git": "..."}}`) for per-mode build metadata. Optional `sha256` is matched before device open.
2. ImageNet labels: UTF-8 `filename class_id` lines (`0-999`), all 1,000 classes required. The runner sorts filenames per class and takes the first five (5,000-image subset, not full validation accuracy).
3. COCO: pass `instances_val2017.json`. The subset is the first 500 images by ascending numeric image ID (JSON-order independent).
4. Tensors: preprocess both stacks once identically. For `foo/bar.JPEG`, write raw LE float32 C-order `[1, ...]` (`len == prod(input_shape)`) to `<tensor-root>/<tensor_set>/foo/bar.JPEG.f32` (for COCO, filename comes from annotations; zero extra packages needed). Or pass `--image-root` and `--preprocess /path/to/preprocessor.py:function` (`(image_path, sample, model) -> LE float32 bytes`; source hash joins the contract). Confirm color order, crop/resize, normalization, class order, and quantization against both models; the example's ResNet convention is only a starting point.
5. Official `uint8` inputs: set `official.input_dtype` to `uint8`. Pre-timing conversion accepts only exact integer floats in [0, 255] so both stacks see identical values. `official.input_shape` may omit batch or reshape the same elements without changing logical order.

The manifest may list multiple models and `--mode` may repeat. Classification outputs must be one flat logits tensor (supply `class_ids` in output-index order if it differs from ImageNet IDs, covering every label). Do not compare unrelated architectures.

For detection, `--postprocess /path/to/file.py:function` receives `(outputs, sample, model)` (`outputs` = `[flat_floats]`, `sample.image_id` = COCO ID) and returns dicts with `category_id`, `score`, and original-pixel `bbox: [x, y, width, height]` after decoding, category mapping, coordinate reversal, and NMS. `bench/examples/detection_postprocess.py:decode` only fits pre-decoded, NMS-filtered 6-value rows with COCO IDs. Record all postprocess params in the manifest (the report hashes the plugin file, not auxiliary files it reads) and use the same plugin for both stacks.

## Timing and metrics

The first selected tensor is prepared once. Warm-up runs first, then N synchronous calls are timed with `perf_counter_ns` (inference + adapter call only; loading, preprocessing, decoding, accuracy, and `hwmon` stay outside timing). Reports median latency (ms) and `FPS = 1000 / median_ms`. Official baseline files are not imported automatically.

After timing, the full deterministic subset runs for accuracy: top-1/top-5 fractions for classification; COCO bbox mAP (IoU 0.50:0.05:0.95, 101 recall points, all areas, max 100 detections/image/category, excluding categories without non-crowd positives) for detection. Installed `pycocotools` is preferred; the stdlib Python fallback covers bbox matching, crowds, and interpolation for this aggregate only (no segmentation, keypoints, or area breakdowns; confirm parity against `pycocotools` before publishing).

When the selected BDF exposes one `hwmon`, the runner samples `temp*_input` (mC, prefers `bus`) and `power*_input` (uW, prefers `total`) after each timed call and records medians (select with `--hwmon` if multiple exist). Missing readings stay blank, never zero.

CSVs record stack, compiler/runtime/driver versions and git hashes, artifact SHA-256, dataset identity, prepared-tensor SHA-256, contract hash, timing, and sensor counts. `bench report` refuses duplicate rows and refuses ratios if BDF, dataset, tensor bytes, contract, batch, in-flight count, warm-up, or iteration count differ (equal clocks, thermals, driver settings, and model weights remain the operator's responsibility).

## Silicon lane commands

Initialize suite submodules first. Official runs need `qbruntime` and NumPy; the open path uses Python stdlib only. Both runs must use the same card (switching drivers between sessions). Commands for `single` mode:

```sh
cd /path/to/aries-open-suite
export MODELS=/path/to/models.json
export TENSORS=/path/to/prepared-tensors
export IMAGENET_LABELS=/path/to/imagenet-val-labels.txt
export BDF=0000:01:00.0
export OPEN_DEVICE=/dev/aries0
export OFFICIAL_INDEX=0
export OFFICIAL_PYTHON=/path/to/python-with-existing-qbruntime
export OPEN_PYTHON=python3
export OPEN_DRIVER_VERSION=unknown
export OFFICIAL_DRIVER_VERSION=unknown

CARGO_TARGET_DIR=/tmp/suite-bench-runtime-target cargo build --offline --release --manifest-path runtime/Cargo.toml -p aries-ffi
PYTHONDONTWRITEBYTECODE=1 "$OPEN_PYTHON" -m bench run --models "$MODELS" --stack ours --mode single --tensor-root "$TENSORS" --imagenet-labels "$IMAGENET_LABELS" --library /tmp/suite-bench-runtime-target/release/libaries_open_rt.so --device "$OPEN_DEVICE" --pci-bdf "$BDF" --driver aries-open-driver --driver-version "$OPEN_DRIVER_VERSION" --driver-git "$(git -C driver rev-parse HEAD)" --runtime-git "$(git -C runtime rev-parse HEAD)" --warmup 20 --iterations 100 --output ours-single.csv

# Switch to the official stack on the same BDF before this command.
PYTHONDONTWRITEBYTECODE=1 "$OFFICIAL_PYTHON" -m bench run --models "$MODELS" --stack official --mode single --tensor-root "$TENSORS" --imagenet-labels "$IMAGENET_LABELS" --device-index "$OFFICIAL_INDEX" --pci-bdf "$BDF" --driver official --driver-version "$OFFICIAL_DRIVER_VERSION" --warmup 20 --iterations 100 --output official-single.csv

PYTHONDONTWRITEBYTECODE=1 "$OPEN_PYTHON" -m bench report ours-single.csv official-single.csv --output comparison.md
```

Other modes (`multi`, `global4`, `global8`) in one open-session CSV (official runs refuse these modes without `--official-config`):

```sh
PYTHONDONTWRITEBYTECODE=1 "$OPEN_PYTHON" -m bench run --models "$MODELS" --stack ours --mode multi --mode global4 --mode global8 --tensor-root "$TENSORS" --imagenet-labels "$IMAGENET_LABELS" --library /tmp/suite-bench-runtime-target/release/libaries_open_rt.so --device "$OPEN_DEVICE" --pci-bdf "$BDF" --driver aries-open-driver --driver-version "$OPEN_DRIVER_VERSION" --driver-git "$(git -C driver rev-parse HEAD)" --runtime-git "$(git -C runtime rev-parse HEAD)" --warmup 20 --iterations 100 --output ours-other-modes.csv
```

A config factory has signature `factory(qbruntime_module, mode) -> model_config` (file hash and function name are recorded; the operator owns mode/allocation correctness):

```sh
export VERIFIED_FACTORY=/path/to/verified-mode-config.py:factory
PYTHONDONTWRITEBYTECODE=1 "$OFFICIAL_PYTHON" -m bench run --models "$MODELS" --stack official --mode multi --mode global4 --mode global8 --official-config "$VERIFIED_FACTORY" --tensor-root "$TENSORS" --imagenet-labels "$IMAGENET_LABELS" --device-index "$OFFICIAL_INDEX" --pci-bdf "$BDF" --driver official --driver-version "$OFFICIAL_DRIVER_VERSION" --warmup 20 --iterations 100 --output official-other-modes.csv
PYTHONDONTWRITEBYTECODE=1 "$OPEN_PYTHON" -m bench report ours-other-modes.csv official-other-modes.csv --output other-modes.md
```

Detection-only manifest (COCO annotations + model-specific decoder):

```sh
export DETECTION_MODELS=/path/to/detection-models.json
export DETECTION_TENSORS=/path/to/prepared-detection-tensors
export COCO_ANNOTATIONS=/path/to/instances_val2017.json
export DETECTION_DECODER=/path/to/decoder.py:decode
PYTHONDONTWRITEBYTECODE=1 "$OPEN_PYTHON" -m bench run --models "$DETECTION_MODELS" --stack ours --mode single --tensor-root "$DETECTION_TENSORS" --coco-annotations "$COCO_ANNOTATIONS" --postprocess "$DETECTION_DECODER" --library /tmp/suite-bench-runtime-target/release/libaries_open_rt.so --device "$OPEN_DEVICE" --pci-bdf "$BDF" --driver aries-open-driver --driver-version "$OPEN_DRIVER_VERSION" --driver-git "$(git -C driver rev-parse HEAD)" --runtime-git "$(git -C runtime rev-parse HEAD)" --warmup 20 --iterations 100 --output ours-coco-single.csv

# Switch to the official stack on the same BDF before this command.
PYTHONDONTWRITEBYTECODE=1 "$OFFICIAL_PYTHON" -m bench run --models "$DETECTION_MODELS" --stack official --mode single --tensor-root "$DETECTION_TENSORS" --coco-annotations "$COCO_ANNOTATIONS" --postprocess "$DETECTION_DECODER" --device-index "$OFFICIAL_INDEX" --pci-bdf "$BDF" --driver official --driver-version "$OFFICIAL_DRIVER_VERSION" --warmup 20 --iterations 100 --output official-coco-single.csv
PYTHONDONTWRITEBYTECODE=1 "$OPEN_PYTHON" -m bench report ours-coco-single.csv official-coco-single.csv --output coco-comparison.md
```

Mixed manifests take both dataset flags. CSV and report paths must not already exist.

Hardware-free tests from the suite root:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s bench/tests -t . -v
```
