# MLA100 vision benchmark

The benchmark runs one stack per invocation and writes one CSV for the supplied
model/mode list. It measures batch 1 and **one synchronous request in flight**.
`multi` is a core mode here, not a concurrent throughput test. There is no LLM
token/s or TTFT measurement. It does not install packages, download models,
compile them, modify drivers, or prepare images.

The official adapter uses the installed `mobilint-qb-runtime` distribution's
`qbruntime` import, as described on [PyPI](https://pypi.org/project/mobilint-qb-runtime/).
Its `single` configuration follows the public [Mobilint classification example](https://github.com/mobilint/mblt-sdk-tutorial/blob/ba6246c875a09a5ca47f95143f7f0cc044482145/runtime/python/image_classification/inference_mxq.py).
For `multi`, `global4`, and `global8`, this harness requires an explicitly
provided `--official-config` factory; it does not
guess those API calls. The open adapter calls the public `libaries_open_rt` C
ABI. It requests each mode explicitly. The pinned ABI only returns the first
output; models must have exactly one input and one output as reported by
`aries_open_rt_inspect_mxq`. Multi-output detectors need a runtime ABI extension.

## Inputs and reproducibility

Use the same model list, labels, prepared tensors, postprocessor, warm-up,
iteration count, and PCI card for both runs. The lane must confirm that the
official device index and open device path refer to the specified BDF, and
must arrange the appropriate driver for each run. The harness records the
operator-supplied BDF and driver provenance; it cannot prove the mapping or
the origin of a local model file. Do not run competing workloads on the card.

1. Copy `bench/examples/models.json` to a working directory and edit it. Paths
   are relative to that JSON file unless absolute. The example identifies a
   [public ResNet-50 model](https://huggingface.co/mobilint/ResNet50.tv1_in1k)
   and its published artifact digest; put that exact `.mxq` at the indicated
   path. Supply an equivalent model compiled with `mxcc` for ours. Enter the
   actual compiler version and git hash that produced each artifact; write
   `unknown` only when genuinely unavailable. `source` for official must be a
   `mobilint/<repo>` HF ID; record the actual HF revision. A shared `path` can
   be replaced by `paths: {"single": "...", "global8": "..."}` when each
   mode uses a different MXQ. Optional `by_mode` entries override individual
   fields, for example `"by_mode": {"single": {"sha256": "...",
   "compiler_version": "...", "compiler_git": "..."}}`; use this when
   per-mode builds have different provenance. Optional `sha256` is matched
   against the file digest before device open.
2. Provide ImageNet validation labels as UTF-8 `filename class_id` lines with
   zero-based IDs 0-999. The runner sorts filenames within each class, takes
   the first five, and requires all 1,000 classes. This defines the 5,000-image
   subset; it is not the official full validation accuracy.
3. For COCO, provide the standard `instances_val2017.json`. The subset is the
   first 500 images by ascending numeric image ID, independent of JSON order.
   Detection requires a model-specific postprocessor described below.
4. Prepare both stacks' inputs once using the **same** model-specific image
   preprocessing. For sample `foo/bar.JPEG`, write raw little-endian float32,
   C-order, to `<tensor-root>/<tensor_set>/foo/bar.JPEG.f32`; its number of
   floats must equal `input_shape`'s product and the first dimension is 1. For
   COCO the filename comes from the annotation JSON. No image decoder or new
   package is required by the harness. Alternatively pass `--image-root` and
   `--preprocess /path/to/preprocessor.py:function`. The function receives
   `(image_path, sample, model)` and returns little-endian float32 bytes in the
   same layout; it can use image tools already present in the lane. Its source
   hash becomes part of the comparison contract. The lane owns preprocessing: validate
   color order, crop/resize, normalization, class order, and quantization
   against **both** compiled models before interpreting accuracy. The example
   lists the public tutorial's ResNet input convention as a starting point,
   not as proof that an arbitrary `mxcc` build has the same interface.
5. For official models expecting `uint8`, set `official.input_dtype` to
   `uint8`. Conversion is performed before timing and only accepts exact
   integer float values in [0, 255], so both stacks receive the same numeric
   values. `official.input_shape` may omit the batch dimension or reshape the
   same elements; otherwise it defaults to the shared shape. This changes the
   API representation, not the logical tensor or element order.

The model list can contain multiple entries and `--mode` can be repeated.
Every classification output must be one flat logits tensor. By default output
index equals the ImageNet class ID. Supply `class_ids` in output-index order
if the order differs; every dataset label must appear in the mapping. Do not
compare unrelated model architectures merely because their names match.

For detection, `--postprocess /path/to/file.py:function` receives
`(outputs, sample, model)` after inference. `outputs` is a list containing one
flat list of floats; `sample.image_id` is the selected COCO ID; `model` is the
manifest entry. Return an iterable of dicts with COCO `category_id`, `score`,
and original-image-pixel `bbox: [x, y, width, height]`. The function must
perform the model's decoding, category mapping, coordinate reversal and NMS.
`bench/examples/detection_postprocess.py:decode` is usable only when the
single model output is already decoded, NMS-filtered six-value rows with COCO
IDs. Record all postprocessing parameters in the manifest; the report hashes
the plugin file but not arbitrary files the plugin reads. Use the same plugin
and parameters for both stacks.

## Timing and metrics

The first selected tensor is prepared once. Warm-up calls run first; then N
individual synchronous calls are timed with `perf_counter_ns`. Median latency
is reported in milliseconds and FPS is `1000 / median_ms`. Loading,
preprocessing, output decoding, accuracy evaluation, and hwmon reads are
outside the timed interval. Timing is for inference including the adapter call
and returned output, not end-to-end image preprocessing. Results from the
provided official baseline are not automatically imported.

After timing, the full deterministic subset is inferred for accuracy.
Classification reports top-1/top-5 fractions. Detection reports COCO bbox
mAP over IoU 0.50:0.05:0.95, 101 recall points, all areas, max 100 detections
per image per category; categories without non-crowd positives are excluded.
Installed `pycocotools` is preferred. The dependency-free Python fallback
implements bbox matching, crowd handling and interpolation for this aggregate
only; it does not implement segmentation, keypoints, area-specific summaries,
or the whole COCO API. Verify fallback parity against the lane's installed
`pycocotools` for the intended dataset before using it for published results.

When the selected PCI BDF exposes a single `hwmon`, the runner samples its
`temp*_input` in millidegrees C and `power*_input` in microwatts after each
timed call, recording their medians. It prefers `bus` and `total` labels,
otherwise the first channel; samples can be missing. If multiple hwmon entries
exist, select the card's directory with `--hwmon`. The CSV records its path and
sample counts. No sensor reading means blank fields, never zero by assumption.

CSV columns start with the provided official results header and include stack,
compiler/runtime/driver versions and hashes, actual artifact SHA-256, dataset
identity, prepared-tensor SHA-256, model contract hash, timing and sensor data.
Some provenance is operator supplied and may be `unknown`; a git revision is
not proof that an installed binary came from that revision. Report generation
refuses duplicate rows and refuses a ratio if card BDF, dataset, tensor bytes,
contract, batch, in-flight count, warm-up, or iteration count differ. This
does not establish equal driver settings, clocks, thermals, or model weights.

## Silicon lane commands

Initialize the suite submodules before running these commands.
Use existing environments containing the official PyPI runtime and NumPy;
the open-only path uses the Python standard library. Set the variables to
actual lane paths and values, and edit the example manifest as described.
The two runs may need different driver sessions but **must use the same card**.
The commands below run the common `single` mode.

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

To measure the other open modes in a single CSV, run the following in the open
driver session. The corresponding official rows require an explicit
`--official-config` callback; without it the runner refuses those modes.

```sh
PYTHONDONTWRITEBYTECODE=1 "$OPEN_PYTHON" -m bench run --models "$MODELS" --stack ours --mode multi --mode global4 --mode global8 --tensor-root "$TENSORS" --imagenet-labels "$IMAGENET_LABELS" --library /tmp/suite-bench-runtime-target/release/libaries_open_rt.so --device "$OPEN_DEVICE" --pci-bdf "$BDF" --driver aries-open-driver --driver-version "$OPEN_DRIVER_VERSION" --driver-git "$(git -C driver rev-parse HEAD)" --runtime-git "$(git -C runtime rev-parse HEAD)" --warmup 20 --iterations 100 --output ours-other-modes.csv
```

A config factory is `factory(qbruntime_module, mode) -> model_config`. Its
source file hash and function name are recorded. The lane must establish its
mode and allocation semantics from an allowed source; the harness cannot
independently validate a callback's selection.

When a factory is supplied for those official modes, run and report with:

```sh
export VERIFIED_FACTORY=/path/to/verified-mode-config.py:factory
PYTHONDONTWRITEBYTECODE=1 "$OFFICIAL_PYTHON" -m bench run --models "$MODELS" --stack official --mode multi --mode global4 --mode global8 --official-config "$VERIFIED_FACTORY" --tensor-root "$TENSORS" --imagenet-labels "$IMAGENET_LABELS" --device-index "$OFFICIAL_INDEX" --pci-bdf "$BDF" --driver official --driver-version "$OFFICIAL_DRIVER_VERSION" --warmup 20 --iterations 100 --output official-other-modes.csv
PYTHONDONTWRITEBYTECODE=1 "$OPEN_PYTHON" -m bench report ours-other-modes.csv official-other-modes.csv --output other-modes.md
```

For a detection-only manifest, supply the COCO annotations and the actual
model-specific decoder for both runs:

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

For a mixed manifest supply both dataset arguments. CSV and report paths must
not already exist.

Run hardware-free tests from the suite root:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s bench/tests -t . -v
```
