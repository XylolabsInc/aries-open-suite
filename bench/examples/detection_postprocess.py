# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""Example ONLY for an output already decoded as N x (x,y,w,h,score,COCO id)."""


def decode(outputs, sample, model):
    del sample
    values = outputs[0]
    if len(values) % 6:
        raise ValueError("expected rows of six detection values")
    for index in range(0, len(values), 6):
        x, y, width, height, score, category = values[index : index + 6]
        if score >= model.get("score_threshold", 0.0) and width > 0 and height > 0:
            if category != int(category):
                raise ValueError("category must be an integer COCO category ID")
            yield {
                "bbox": [x, y, width, height],
                "score": score,
                "category_id": int(category),
            }
