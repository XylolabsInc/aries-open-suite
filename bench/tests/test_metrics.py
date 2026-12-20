# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
import copy
import unittest

from bench import metrics


def coco_fixture():
    return {
        "images": [{"id": 1}, {"id": 2}],
        "categories": [{"id": 1}, {"id": 2}],
        "annotations": [
            {
                "id": 1,
                "image_id": 1,
                "category_id": 1,
                "bbox": [0, 0, 10, 10],
                "area": 100,
                "iscrowd": 0,
            },
            {
                "id": 2,
                "image_id": 2,
                "category_id": 1,
                "bbox": [0, 0, 10, 10],
                "area": 100,
                "iscrowd": 0,
            },
            {
                "id": 3,
                "image_id": 1,
                "category_id": 1,
                "bbox": [20, 20, 10, 10],
                "area": 100,
                "iscrowd": 1,
            },
        ],
    }


class MetricTests(unittest.TestCase):
    def test_topk_and_mapping(self):
        values = [([0, 9, 1, 2, 3, 4], 101), ([6, 5, 4, 3, 2, 1], 104)]
        self.assertEqual(
            metrics.classification(values, [100, 101, 102, 103, 104, 105]), (0.5, 1.0)
        )
        with self.assertRaises(ValueError):
            metrics.classification([([float("nan")], 0)])

    def test_coco_fp_crowd_duplicate_and_category_without_gt(self):
        data = coco_fixture()
        detections = [
            {
                "image_id": 1,
                "category_id": 1,
                "bbox": [21, 21, 2, 2],
                "score": 0.99,
            },  # crowd, ignored
            {
                "image_id": 1,
                "category_id": 1,
                "bbox": [40, 40, 2, 2],
                "score": 0.9,
            },  # false positive
            {"image_id": 1, "category_id": 1, "bbox": [0, 0, 10, 10], "score": 0.8},
            {"image_id": 2, "category_id": 1, "bbox": [0, 0, 10, 10], "score": 0.7},
            {
                "image_id": 1,
                "category_id": 1,
                "bbox": [0, 0, 10, 10],
                "score": 0.6,
            },  # duplicate
            {
                "image_id": 1,
                "category_id": 2,
                "bbox": [0, 0, 10, 10],
                "score": 0.9,
            },  # no positives
        ]
        self.assertAlmostEqual(
            metrics.coco_fallback(data, detections), 2 / 3, places=12
        )
        self.assertEqual(metrics.coco_fallback(data, []), 0.0)

    def test_coco_ten_iou_thresholds(self):
        data = coco_fixture()
        data["images"] = data["images"][:1]
        data["annotations"] = data["annotations"][:1]
        detection = {
            "image_id": 1,
            "category_id": 1,
            "bbox": [0, 0, 7, 10],
            "score": 0.8,
        }
        self.assertAlmostEqual(metrics.coco_fallback(data, [detection]), 0.5, places=12)

    def test_coco_max_100_per_image(self):
        data = coco_fixture()
        data["images"] = data["images"][:1]
        data["annotations"] = data["annotations"][:1]
        false = {"image_id": 1, "category_id": 1, "bbox": [30, 30, 1, 1], "score": 0.9}
        true = {"image_id": 1, "category_id": 1, "bbox": [0, 0, 10, 10], "score": 0.8}
        self.assertEqual(metrics.coco_fallback(data, [false] * 100 + [true]), 0)

    def test_coco_bad_output_and_no_gt_rejected(self):
        data = coco_fixture()
        bad = {"image_id": 3, "category_id": 1, "bbox": [0, 0, 10, 10], "score": 1}
        with self.assertRaises(ValueError):
            metrics.coco_fallback(data, [bad])
        crowd_only = copy.deepcopy(data)
        crowd_only["annotations"] = [crowd_only["annotations"][-1]]
        with self.assertRaises(ValueError):
            metrics.coco_fallback(crowd_only, [])

    def test_optional_coco_api_matches_fallback(self):
        try:
            import pycocotools  # noqa: F401
        except ImportError:
            self.skipTest("pycocotools not installed")
        data = coco_fixture()
        detections = [
            {"image_id": 1, "category_id": 1, "bbox": [20, 20, 2, 2], "score": 0.95},
            {"image_id": 1, "category_id": 1, "bbox": [30, 30, 3, 3], "score": 0.9},
            {"image_id": 1, "category_id": 1, "bbox": [0, 0, 10, 10], "score": 0.8},
            {"image_id": 2, "category_id": 1, "bbox": [0, 0, 7, 10], "score": 0.7},
        ]
        native, name = metrics.coco_map(copy.deepcopy(data), copy.deepcopy(detections))
        self.assertEqual(name, "pycocotools")
        self.assertAlmostEqual(
            native, metrics.coco_fallback(data, detections), places=10
        )


if __name__ == "__main__":
    unittest.main()
