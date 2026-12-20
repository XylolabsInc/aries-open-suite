# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""Deterministic selection of the requested validation subsets."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path, PurePosixPath


@dataclass(frozen=True)
class Sample:
    name: str
    label: int = -1
    image_id: int = -1


def safe_name(name):
    path = PurePosixPath(name)
    if not name or path.is_absolute() or any(p in ("..", ".") for p in path.parts):
        raise ValueError("dataset filenames must be relative and cannot contain '..'")
    return path.as_posix()


def digest_json(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def imagenet_subset(label_file, classes=1000, per_class=5):
    """Select the first names lexically in each zero-based class.

    The label file is a whitespace-separated image filename and class index.
    The optional size arguments exist for unit tests; the CLI fixes 1000 and 5.
    """
    groups = {i: [] for i in range(classes)}
    seen = set()
    for line_number, line in enumerate(Path(label_file).read_text().splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        fields = line.split()
        if len(fields) != 2:
            raise ValueError("invalid ImageNet label line {}".format(line_number))
        name = safe_name(fields[0])
        label = int(fields[1])
        if name in seen or label not in groups:
            raise ValueError(
                "duplicate filename or invalid class at line {}".format(line_number)
            )
        seen.add(name)
        groups[label].append(name)
    samples = []
    for label in range(classes):
        names = sorted(groups[label])
        if len(names) < per_class:
            raise ValueError(
                "ImageNet class {} has fewer than {} images".format(label, per_class)
            )
        samples.extend(Sample(name, label) for name in names[:per_class])
    identity = [(s.name, s.label) for s in samples]
    return samples, digest_json(identity)


def coco_subset(annotation_file, count=500):
    """Take the first image IDs in ascending numeric order, retaining annotations."""
    data = json.loads(Path(annotation_file).read_text())
    images = data["images"]
    image_ids = [int(image["id"]) for image in images]
    if len(image_ids) != len(set(image_ids)):
        raise ValueError("duplicate COCO image ID")
    if len(images) < count:
        raise ValueError("COCO annotation file has fewer than {} images".format(count))
    selected = sorted(images, key=lambda image: int(image["id"]))[:count]
    samples = [
        Sample(safe_name(image["file_name"]), image_id=int(image["id"]))
        for image in selected
    ]
    if len({s.name for s in samples}) != len(samples):
        raise ValueError("duplicate COCO filename")
    ids = {s.image_id for s in samples}
    subset = dict(data)
    subset["images"] = selected
    subset["annotations"] = [
        a for a in data["annotations"] if int(a["image_id"]) in ids
    ]
    # Include the full selected ground truth and category mapping in the identity.
    identity = {key: subset[key] for key in ("images", "annotations", "categories")}
    return samples, subset, digest_json(identity)
