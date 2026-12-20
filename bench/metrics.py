# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""Classification and COCO bounding-box metrics; no mandatory dependencies."""

from collections import defaultdict
import contextlib
import io
import math
import numbers


def classification(scores_and_labels, class_ids=None):
    total = hits1 = hits5 = 0
    for scores, label in scores_and_labels:
        scores = list(scores)
        if not scores or any(not math.isfinite(float(score)) for score in scores):
            raise ValueError("classification logits must be nonempty and finite")
        mapping = list(range(len(scores))) if class_ids is None else list(class_ids)
        if (
            len(mapping) != len(scores)
            or len(set(mapping)) != len(mapping)
            or label not in mapping
        ):
            raise ValueError("class mapping does not match output and dataset labels")
        ranked = sorted(range(len(scores)), key=lambda i: (-float(scores[i]), i))
        predicted = [mapping[i] for i in ranked[:5]]
        hits1 += predicted[0] == label
        hits5 += label in predicted
        total += 1
    if not total:
        raise ValueError("classification dataset is empty")
    return hits1 / total, hits5 / total


def _iou(detection, truth, crowd):
    x, y, w, h = map(float, detection)
    gx, gy, gw, gh = map(float, truth)
    intersection = max(0.0, min(x + w, gx + gw) - max(x, gx)) * max(
        0.0, min(y + h, gy + gh) - max(y, gy)
    )
    area = w * h
    union = area if crowd else area + gw * gh - intersection
    return intersection / union if union > 0 else 0.0


def _validate_boxes(dataset, predictions):
    image_ids = {int(image["id"]) for image in dataset["images"]}
    categories = {int(cat["id"]) for cat in dataset["categories"]}
    for detection in predictions:
        if isinstance(detection["category_id"], bool) or not isinstance(
            detection["category_id"], numbers.Integral
        ):
            raise ValueError("detection category_id must be an integer COCO ID")
        if (
            int(detection["image_id"]) not in image_ids
            or int(detection["category_id"]) not in categories
        ):
            raise ValueError("detection has an unknown image or category")
        box = detection["bbox"]
        if len(box) != 4 or any(
            not isinstance(x, numbers.Real) or not math.isfinite(x) for x in box
        ):
            raise ValueError("detection bbox must contain four finite numbers")
        if (
            float(box[2]) <= 0
            or float(box[3]) <= 0
            or not isinstance(detection["score"], numbers.Real)
            or not math.isfinite(detection["score"])
        ):
            raise ValueError("detection needs positive width/height and a finite score")


def coco_fallback(dataset, predictions):
    """COCO bbox AP: all areas, max 100/image/category, 10 IoUs, 101 recalls.

    Crowd boxes absorb detections using intersection/detection-area IoU. Categories
    without non-crowd ground truth are omitted, as in COCOeval. Input is already
    postprocessed (category IDs, NMS, original-image xywh pixel boxes).
    """
    _validate_boxes(dataset, predictions)
    image_ids = sorted(int(image["id"]) for image in dataset["images"])
    image_set = set(image_ids)
    categories = sorted(int(cat["id"]) for cat in dataset["categories"])
    gts = defaultdict(list)
    dts = defaultdict(list)
    for gt in dataset["annotations"]:
        if int(gt["image_id"]) in image_set:
            gts[(int(gt["image_id"]), int(gt["category_id"]))].append(gt)
    for dt in predictions:
        dts[(int(dt["image_id"]), int(dt["category_id"]))].append(dt)
    all_aps = []
    for category in categories:
        positives = sum(
            not bool(g.get("iscrowd", 0)) and 0 <= float(g["area"]) <= 1e10
            for image in image_ids
            for g in gts[(image, category)]
        )
        if not positives:
            continue
        for threshold_index in range(10):
            threshold = 0.5 + 0.05 * threshold_index
            outcomes = []
            for image in image_ids:
                truths = sorted(
                    gts[(image, category)],
                    key=lambda g: (
                        bool(g.get("iscrowd", 0)) or not (0 <= float(g["area"]) <= 1e10)
                    ),
                )
                detections = sorted(
                    dts[(image, category)], key=lambda d: -float(d["score"])
                )[:100]
                matched = set()
                for detection in detections:
                    best = -1
                    best_iou = threshold
                    for index, gt in enumerate(truths):
                        crowd = bool(gt.get("iscrowd", 0))
                        ignored = crowd or not (0 <= float(gt["area"]) <= 1e10)
                        if index in matched and not crowd:
                            continue
                        if best >= 0:
                            previous = truths[best]
                            previous_ignored = bool(previous.get("iscrowd", 0)) or not (
                                0 <= float(previous["area"]) <= 1e10
                            )
                            if not previous_ignored and ignored:
                                break
                        overlap = _iou(detection["bbox"], gt["bbox"], crowd)
                        if overlap >= best_iou:
                            best, best_iou = index, overlap
                    ignored = False
                    if best >= 0:
                        gt = truths[best]
                        ignored = bool(gt.get("iscrowd", 0)) or not (
                            0 <= float(gt["area"]) <= 1e10
                        )
                        matched.add(best)
                    elif (
                        float(detection["bbox"][2]) * float(detection["bbox"][3]) > 1e10
                    ):
                        ignored = True
                    outcomes.append(
                        (float(detection["score"]), best >= 0 and not ignored, ignored)
                    )
            # Python's stable sort preserves per-image/insertion order for tied scores.
            outcomes.sort(key=lambda item: -item[0])
            tp = fp = 0
            recalls, precisions = [], []
            for _, is_true, ignored in outcomes:
                if ignored:
                    continue
                tp += bool(is_true)
                fp += not bool(is_true)
                recalls.append(tp / positives)
                precisions.append(tp / (tp + fp))
            for i in range(len(precisions) - 2, -1, -1):
                precisions[i] = max(precisions[i], precisions[i + 1])
            sampled = []
            index = 0
            for point in range(101):
                recall = point / 100.0
                while index < len(recalls) and recalls[index] < recall:
                    index += 1
                sampled.append(precisions[index] if index < len(recalls) else 0.0)
            all_aps.append(sum(sampled) / 101)
    if not all_aps:
        raise ValueError("no non-crowd ground truth in selected COCO subset")
    return sum(all_aps) / len(all_aps)


def coco_map(dataset, predictions, force_fallback=False):
    """Return (AP, evaluator name); prefer installed pycocotools when available."""
    _validate_boxes(dataset, predictions)
    if not force_fallback:
        try:
            from pycocotools.coco import COCO
            from pycocotools.cocoeval import COCOeval
        except ImportError:
            pass
        else:
            # COCO.loadRes([]) fails in some releases; the fallback has identical
            # zero-detection semantics and also checks for a valid denominator.
            if predictions:
                with contextlib.redirect_stdout(io.StringIO()):
                    gt = COCO()
                    gt.dataset = dict(dataset)
                    gt.dataset.setdefault("info", {})
                    gt.createIndex()
                    dt = gt.loadRes(predictions)
                    evaluator = COCOeval(gt, dt, "bbox")
                    evaluator.params.imgIds = sorted(
                        int(i["id"]) for i in dataset["images"]
                    )
                    evaluator.evaluate()
                    evaluator.accumulate()
                    evaluator.summarize()
                score = float(evaluator.stats[0])
                if score < 0:
                    raise ValueError(
                        "no non-crowd ground truth in selected COCO subset"
                    )
                return score, "pycocotools"
    return coco_fallback(dataset, predictions), "python-coco-bbox"
