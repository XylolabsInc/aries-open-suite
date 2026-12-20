# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""Batch-one benchmark runner and CSV serialization."""

import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import statistics
import time

from . import datasets, metrics


FIELDS = [
    "model",
    "input size",
    "mode",
    "batch",
    "FPS",
    "latency ms",
    "card W",
    "accuracy",
    "dataset subset",
    "qbruntime version",
    "stack",
    "compiler",
    "compiler version",
    "compiler git",
    "runtime",
    "runtime version",
    "runtime git",
    "driver",
    "driver version",
    "driver git",
    "suite git",
    "card pci bdf",
    "device",
    "temperature C",
    "hwmon path",
    "hwmon samples",
    "warmup",
    "iterations",
    "in flight",
    "input shape",
    "output elements",
    "dataset sha256",
    "tensor sha256",
    "contract sha256",
    "model sha256",
    "model source",
    "model revision",
    "top1",
    "top5",
    "coco map50-95",
    "accuracy evaluator",
    "official mode config",
    "runtime input dtype",
    "runtime input shape",
]


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_function(spec):
    """Load an explicitly supplied file.py:function and return callable plus hash."""
    if not spec:
        return None, "none"
    filename, separator, name = spec.rpartition(":")
    if not separator or not filename or not name:
        raise ValueError("plugin must be specified as path.py:function")
    path = Path(filename).resolve(strict=True)
    digest = file_sha256(path)
    module_spec = importlib.util.spec_from_file_location("bench_plugin_" + digest, path)
    if module_spec is None or module_spec.loader is None:
        raise ValueError("cannot load plugin {}".format(path))
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    function = getattr(module, name)
    if not callable(function):
        raise ValueError("plugin entry is not callable")
    return function, digest + ":" + name


def load_manifest(path):
    path = Path(path).resolve(strict=True)
    data = json.loads(path.read_text())
    if (
        data.get("schema") != 1
        or not isinstance(data.get("models"), list)
        or not data["models"]
    ):
        raise ValueError("model list must have schema 1 and a non-empty models list")
    seen = set()
    for model in data["models"]:
        name = model["name"]
        if not isinstance(name, str) or not name or name in seen:
            raise ValueError("model names must be non-empty and unique")
        seen.add(name)
        if (model["task"], model["dataset"]) not in (
            ("classification", "imagenet"),
            ("detection", "coco"),
        ):
            raise ValueError("expected classification/imagenet or detection/coco")
        shape = model["input_shape"]
        if (
            not shape
            or shape[0] != 1
            or any(type(n) is not int or n <= 0 for n in shape)
        ):
            raise ValueError(
                "input_shape must have positive integer dimensions with batch 1"
            )
        if type(model["output_elements"]) is not int or model["output_elements"] <= 0:
            raise ValueError("output_elements must be a positive integer")
        datasets.safe_name(model["tensor_set"])
        if not model.get("input_size"):
            raise ValueError("input_size is required")
        if model["task"] == "classification" and "class_ids" in model:
            ids = model["class_ids"]
            if len(ids) != model["output_elements"] or len(set(ids)) != len(ids):
                raise ValueError("class_ids must uniquely map every output element")
        official = model.get("official", {})
        if official.get("input_dtype", "float32") not in ("float32", "uint8"):
            raise ValueError("official input_dtype must be float32 or uint8")
        shape_override = official.get("input_shape", shape)
        if (
            not shape_override
            or any(type(n) is not int or n <= 0 for n in shape_override)
            or math.prod(shape_override) != math.prod(shape)
        ):
            raise ValueError(
                "official input_shape must preserve the number of input elements"
            )
    return path.parent, data["models"]


def artifact(base, model, stack, mode):
    common = model[stack]
    override = common.get("by_mode", {}).get(mode, {})
    info = dict(common)
    info.update(override)
    path = override.get("path") or info.get("paths", {}).get(mode, info.get("path"))
    if not path:
        raise ValueError("{} has no {} model for {}".format(model["name"], stack, mode))
    path = (base / path).resolve(strict=True)
    if not path.is_file() or path.suffix.lower() != ".mxq":
        raise ValueError("model artifact must be an existing .mxq file")
    if stack == "official":
        source = info.get("source", "")
        if not source.startswith("mobilint/") or source.count("/") != 1:
            raise ValueError(
                "official model source must identify a public mobilint/* HF repo"
            )
    for key in ("compiler_version", "compiler_git"):
        if not isinstance(info.get(key), str) or not info[key]:
            raise ValueError(
                "{} must provide {}; use 'unknown' if unavailable".format(stack, key)
            )
    if stack == "official":
        shape = info.get("input_shape", model["input_shape"])
        if info.get("input_dtype", "float32") not in ("float32", "uint8"):
            raise ValueError("official input_dtype must be float32 or uint8")
        if (
            not shape
            or any(type(n) is not int or n <= 0 for n in shape)
            or math.prod(shape) != math.prod(model["input_shape"])
        ):
            raise ValueError(
                "official input_shape must preserve the number of input elements"
            )
    actual_hash = file_sha256(path)
    expected_hash = info.get("sha256")
    if expected_hash and actual_hash != expected_hash:
        raise ValueError("artifact sha256 does not match manifest for {}".format(path))
    return path, info, actual_hash


def read_tensor(root, tensor_set, sample, shape):
    root = Path(root).resolve(strict=True)
    relative = (
        datasets.safe_name(tensor_set) + "/" + datasets.safe_name(sample.name) + ".f32"
    )
    path = (root / relative).resolve(strict=True)
    if root not in path.parents:
        raise ValueError("tensor path escapes tensor root")
    raw = path.read_bytes()
    elements = math.prod(shape)
    if len(raw) != 4 * elements:
        raise ValueError("{}: expected {} float32 values".format(path, elements))
    return raw


def read_image_tensor(root, sample, model, preprocess):
    root = Path(root).resolve(strict=True)
    path = (root / datasets.safe_name(sample.name)).resolve(strict=True)
    if root not in path.parents or not path.is_file():
        raise ValueError("image path escapes image root or is not a file")
    raw = preprocess(path, sample, model)
    if not isinstance(raw, (bytes, bytearray, memoryview)):
        raise ValueError("preprocessor must return little-endian float32 bytes")
    raw = bytes(raw)
    if len(raw) != 4 * math.prod(model["input_shape"]):
        raise ValueError("preprocessor returned the wrong number of float32 values")
    return raw


def find_hwmon(bdf, explicit=None, sysroot=Path("/sys/bus/pci/devices")):
    if explicit:
        return Path(explicit)
    candidates = sorted((sysroot / bdf / "hwmon").glob("hwmon*"))
    if len(candidates) > 1:
        raise ValueError("multiple hwmon devices under selected PCI card; pass --hwmon")
    return candidates[0] if candidates else None


def hwmon_sample(path):
    if path is None:
        return None, None
    path = Path(path)
    values = []
    for prefix, preferred, factor in (
        ("temp", "bus", 1000),
        ("power", "total", 1000000),
    ):
        sensors = sorted(path.glob(prefix + "*_input"))
        labeled = []
        for sensor in sensors:
            try:
                label = (
                    sensor.with_name(sensor.name.replace("_input", "_label"))
                    .read_text()
                    .strip()
                )
                if label == preferred:
                    labeled.append(sensor)
            except OSError:
                pass
        chosen = labeled[0] if labeled else (sensors[0] if sensors else None)
        try:
            values.append(int(chosen.read_text().strip()) / factor if chosen else None)
        except (OSError, ValueError):
            values.append(None)
    return tuple(values)


def measure(
    backend, prepared, warmup, iterations, sensor_path, clock=time.perf_counter_ns
):
    for _ in range(warmup):
        backend.infer(prepared)
    latencies, temps, powers = [], [], []
    for _ in range(iterations):
        start = clock()
        backend.infer(prepared)
        elapsed = clock() - start
        if elapsed <= 0:
            raise ValueError("non-positive clock duration")
        latencies.append(elapsed / 1_000_000)
        temp, power = hwmon_sample(sensor_path)
        if temp is not None:
            temps.append(temp)
        if power is not None:
            powers.append(power)
    med = statistics.median(latencies)
    return {
        "latency ms": med,
        "FPS": 1000 / med,
        "temperature C": statistics.median(temps) if temps else "",
        "card W": statistics.median(powers) if powers else "",
        "hwmon samples": "temp={},power={}".format(len(temps), len(powers)),
    }


def evaluate(backend, model, samples, coco_data, input_loader, postprocess):
    digest = hashlib.sha256()

    def outputs():
        for sample in samples:
            raw = input_loader(sample)
            name = sample.name.encode("utf-8")
            digest.update(len(name).to_bytes(8, "little"))
            digest.update(name)
            digest.update(len(raw).to_bytes(8, "little"))
            digest.update(raw)
            prepared = backend.prepare(raw, model["input_shape"])
            result = backend.outputs(backend.infer(prepared))
            yield sample, result

    if model["task"] == "classification":
        top1, top5 = metrics.classification(
            ((result[0], sample.label) for sample, result in outputs()),
            model.get("class_ids"),
        )
        return {
            "top1": top1,
            "top5": top5,
            "accuracy": "top1={:.3%}; top5={:.3%}".format(top1, top5),
            "accuracy evaluator": "classification",
            "tensor sha256": digest.hexdigest(),
        }
    if postprocess is None:
        raise ValueError("detection requires --postprocess path.py:function")
    predictions = []
    for sample, result in outputs():
        for box in postprocess(result, sample, model):
            record = dict(box)
            if "image_id" in record and int(record["image_id"]) != sample.image_id:
                raise ValueError("postprocessor returned the wrong COCO image ID")
            record["image_id"] = sample.image_id
            predictions.append(record)
    ap, evaluator = metrics.coco_map(coco_data, predictions)
    return {
        "coco map50-95": ap,
        "accuracy": "bbox mAP50-95={:.3%}".format(ap),
        "accuracy evaluator": evaluator,
        "tensor sha256": digest.hexdigest(),
    }


def write_csv(path, rows):
    # Do not overwrite another run. A failure before this point produces no CSV.
    with open(path, "x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)
