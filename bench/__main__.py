# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""python -m bench run ... | report ..."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

from . import backends, datasets, report, runner


def git_revision(path):
    try:
        result = subprocess.run(
            ["git", "-C", str(path), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip() or "unknown"
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def run(args):
    if args.warmup < 0 or args.iterations < 1:
        raise ValueError("warmup must be nonnegative and iterations positive")
    if not re.fullmatch(
        r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]", args.pci_bdf
    ):
        raise ValueError("--pci-bdf must be a full PCI address such as 0000:01:00.0")
    if args.device_index < 0:
        raise ValueError("device index must be nonnegative")
    if Path(args.output).exists():
        raise ValueError("output CSV already exists")
    manifest_dir, models = runner.load_manifest(args.models)
    modes = list(dict.fromkeys(args.mode))
    if (
        args.stack == "official"
        and any(mode != "single" for mode in modes)
        and not args.official_config
    ):
        raise ValueError(
            "official modes beyond single require a verified --official-config factory"
        )
    if args.stack == "ours" and not args.library:
        raise ValueError("--library is required for the open runtime")
    postprocess, post_hash = runner.load_function(args.postprocess)
    preprocess, preprocess_hash = runner.load_function(args.preprocess)
    if bool(args.image_root) != bool(preprocess):
        raise ValueError("--image-root and --preprocess must be supplied together")
    factory, factory_hash = runner.load_function(args.official_config)
    if args.official_config and args.stack != "official":
        raise ValueError("--official-config is only for the official stack")
    selected = {}
    for model in models:
        dataset = model["dataset"]
        if dataset == "imagenet" and dataset not in selected:
            if not args.imagenet_labels:
                raise ValueError("--imagenet-labels is required")
            samples, digest = datasets.imagenet_subset(args.imagenet_labels)
            selected[dataset] = (samples, None, digest, "imagenet-val-5-per-class-5000")
        if dataset == "coco" and dataset not in selected:
            if not args.coco_annotations:
                raise ValueError("--coco-annotations is required")
            samples, coco, digest = datasets.coco_subset(args.coco_annotations)
            selected[dataset] = (
                samples,
                coco,
                digest,
                "coco-val2017-first-500-image-id",
            )
        if model["task"] == "detection" and not postprocess:
            raise ValueError("detection requires --postprocess path.py:function")
    # Validate model paths and provenance before opening any device.
    artifacts = {
        (m["name"], mode): runner.artifact(manifest_dir, m, args.stack, mode)
        for m in models
        for mode in modes
    }
    sensor_path = runner.find_hwmon(args.pci_bdf, args.hwmon)
    suite_dir = Path(__file__).resolve().parent.parent
    rows = []
    for model in models:
        samples, coco, subset_hash, subset_name = selected[model["dataset"]]

        def input_loader(sample):
            if args.image_root:
                return runner.read_image_tensor(
                    args.image_root, sample, model, preprocess
                )
            return runner.read_tensor(
                args.tensor_root, model["tensor_set"], sample, model["input_shape"]
            )

        for mode in modes:
            model_path, info, model_hash = artifacts[(model["name"], mode)]
            if args.stack == "ours":
                backend = backends.OpenBackend(
                    args.library,
                    args.device,
                    model_path,
                    mode,
                    model["output_elements"],
                )
                runtime_name = "aries-open-runtime"
                device = args.device
            else:
                backend = backends.OfficialBackend(
                    model_path,
                    mode,
                    args.device_index,
                    model["output_elements"],
                    factory,
                    info.get("input_dtype", "float32"),
                    info.get("input_shape"),
                )
                runtime_name = "mobilint-qb-runtime"
                device = "official-index:{}".format(args.device_index)
            try:
                first = input_loader(samples[0])
                prepared = backend.prepare(first, model["input_shape"])
                measured = runner.measure(
                    backend, prepared, args.warmup, args.iterations, sensor_path
                )
                accuracy = runner.evaluate(
                    backend, model, samples, coco, input_loader, postprocess
                )
                if input_loader(samples[0]) != first:
                    raise ValueError(
                        "preprocessing changed the timed input during the run"
                    )
                contract = {
                    "model_config": {
                        key: value
                        for key, value in model.items()
                        if key not in ("ours", "official")
                    },
                    "preprocessor": preprocess_hash if preprocess else "prepared-f32",
                    "postprocess": post_hash
                    if model["task"] == "detection"
                    else "built-in-classification-v1",
                }
                row = {
                    "model": model["name"],
                    "input size": model["input_size"],
                    "mode": mode,
                    "batch": 1,
                    "dataset subset": subset_name,
                    "stack": args.stack,
                    "qbruntime version": backend.version
                    if args.stack == "official"
                    else "",
                    "compiler": "qb-compiler" if args.stack == "official" else "mxcc",
                    "compiler version": info["compiler_version"],
                    "compiler git": info["compiler_git"],
                    "runtime": runtime_name,
                    "runtime version": backend.version,
                    "runtime git": args.runtime_git,
                    "driver": args.driver,
                    "driver version": args.driver_version,
                    "driver git": args.driver_git,
                    "suite git": git_revision(suite_dir),
                    "card pci bdf": args.pci_bdf.lower(),
                    "device": device,
                    "hwmon path": str(sensor_path) if sensor_path else "",
                    "warmup": args.warmup,
                    "iterations": args.iterations,
                    "in flight": 1,
                    "input shape": json.dumps(
                        model["input_shape"], separators=(",", ":")
                    ),
                    "output elements": model["output_elements"],
                    "dataset sha256": subset_hash,
                    "contract sha256": datasets.digest_json(contract),
                    "model sha256": model_hash,
                    "model source": info.get("source", "unknown"),
                    "model revision": info.get("revision", "unknown"),
                    "official mode config": (
                        factory_hash if factory else "public-single-core-example"
                    )
                    if args.stack == "official"
                    else "",
                    "runtime input dtype": info.get("input_dtype", "float32")
                    if args.stack == "official"
                    else "float32",
                    "runtime input shape": json.dumps(
                        info.get("input_shape", model["input_shape"])
                        if args.stack == "official"
                        else model["input_shape"],
                        separators=(",", ":"),
                    ),
                }
                row.update(measured)
                row.update(accuracy)
                rows.append(row)
            finally:
                backend.close()
    runner.write_csv(args.output, rows)


def parser():
    cli = argparse.ArgumentParser(description="MLA100 batch-one benchmark")
    commands = cli.add_subparsers(dest="command", required=True)
    cmd = commands.add_parser(
        "run", help="write one CSV containing all selected model/mode rows"
    )
    cmd.add_argument("--models", required=True, help="schema-1 JSON model list")
    cmd.add_argument("--stack", required=True, choices=("official", "ours"))
    cmd.add_argument(
        "--mode", required=True, action="append", choices=tuple(backends.MODES)
    )
    source = cmd.add_mutually_exclusive_group(required=True)
    source.add_argument("--tensor-root")
    source.add_argument("--image-root")
    cmd.add_argument(
        "--preprocess", help="image plugin path.py:function; requires --image-root"
    )
    cmd.add_argument("--imagenet-labels")
    cmd.add_argument("--coco-annotations")
    cmd.add_argument("--postprocess", help="detection plugin path.py:function")
    cmd.add_argument(
        "--official-config", help="verified mode config factory path.py:function"
    )
    cmd.add_argument("--library", help="path to libaries_open_rt shared library")
    cmd.add_argument("--device", default="/dev/aries0")
    cmd.add_argument("--device-index", type=int, default=0)
    cmd.add_argument("--pci-bdf", required=True)
    cmd.add_argument(
        "--hwmon",
        help="selected card's hwmon directory; automatic under PCI BDF if omitted",
    )
    cmd.add_argument("--warmup", type=int, default=20)
    cmd.add_argument("--iterations", type=int, default=100)
    cmd.add_argument("--driver", required=True)
    cmd.add_argument("--driver-version", required=True)
    cmd.add_argument("--driver-git", default="unknown")
    cmd.add_argument("--runtime-git", default="unknown")
    cmd.add_argument("--output", required=True)
    cmd = commands.add_parser("report", help="produce a Markdown comparison")
    cmd.add_argument("csv", nargs="+")
    cmd.add_argument("--output", required=True)
    return cli


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "run":
            run(args)
        else:
            rendered = report.make_report(args.csv)
            with open(args.output, "x", encoding="utf-8") as output:
                output.write(rendered)
    except (OSError, ValueError, KeyError, ImportError, RuntimeError) as exc:
        print("bench: {}".format(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
