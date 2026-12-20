# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""Join runs conservatively: do not produce ratios for different workloads."""

import csv
import math
from pathlib import Path


COMPARISON_FIELDS = [
    "input size",
    "input shape",
    "output elements",
    "batch",
    "in flight",
    "warmup",
    "iterations",
    "card pci bdf",
    "dataset subset",
    "dataset sha256",
    "tensor sha256",
    "contract sha256",
]


def make_report(paths):
    rows = {}
    for path in paths:
        with Path(path).open(newline="", encoding="utf-8") as stream:
            for row in csv.DictReader(stream):
                if row["stack"] not in ("ours", "official"):
                    raise ValueError("unexpected stack in {}".format(path))
                key = (row["model"], row["mode"], row["stack"])
                if key in rows:
                    raise ValueError("duplicate model/mode/stack: {}".format(key))
                rows[key] = row
    if not rows:
        raise ValueError("no result rows")
    lines = [
        "| Model | Mode | FPS ours | FPS official | Ours / official | Accuracy ours | Accuracy official |",
        "| --- | --- | ---: | ---: | ---: | --- | --- |",
    ]

    def escape(value):
        return str(value).replace("|", "\\|").replace("\n", " ")

    for model, mode in sorted({(k[0], k[1]) for k in rows}):
        ours = rows.get((model, mode, "ours"))
        official = rows.get((model, mode, "official"))
        if ours and official:
            mismatches = [
                key
                for key in COMPARISON_FIELDS
                if not ours.get(key) or ours.get(key) != official.get(key)
            ]
            if mismatches:
                raise ValueError(
                    "{} / {} cannot be compared: different or missing {}".format(
                        model, mode, ", ".join(mismatches)
                    )
                )
        our_fps = float(ours["FPS"]) if ours else None
        off_fps = float(official["FPS"]) if official else None
        if any(
            value is not None and (not math.isfinite(value) or value <= 0)
            for value in (our_fps, off_fps)
        ):
            raise ValueError("FPS must be finite and positive")
        ratio = (
            "{:.3f}x".format(our_fps / off_fps)
            if our_fps is not None and off_fps is not None
            else "—"
        )
        lines.append(
            "| {} | {} | {} | {} | {} | {} | {} |".format(
                escape(model),
                escape(mode),
                "{:.2f}".format(our_fps) if our_fps is not None else "—",
                "{:.2f}".format(off_fps) if off_fps is not None else "—",
                ratio,
                escape(ours["accuracy"]) if ours else "—",
                escape(official["accuracy"]) if official else "—",
            )
        )
    return "\n".join(lines) + "\n"
