# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
from array import array
import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from bench import __main__ as cli
from bench import datasets, report, runner


class FakeBackend:
    calls = 0

    def __init__(self, *args):
        self.version = "fake-1"
        self.closed = False

    def prepare(self, raw, shape):
        return raw

    def infer(self, prepared):
        FakeBackend.calls += 1
        return [1, 0, 0, 0, 0, 0]

    def outputs(self, result):
        return [result]

    def close(self):
        self.closed = True


class DataAndRunnerTests(unittest.TestCase):
    def test_imagenet_selects_five_per_class_and_rejects_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            labels = Path(directory) / "labels.txt"
            labels.write_text(
                "".join(
                    "class{}-{}.jpeg {}\n".format(c, n, c)
                    for c in range(1000)
                    for n in range(6, 0, -1)
                )
            )
            samples, digest = datasets.imagenet_subset(labels)
            self.assertEqual(len(samples), 5000)
            self.assertEqual(
                [s.name for s in samples[:5]],
                ["class0-{}.jpeg".format(i) for i in range(1, 6)],
            )
            self.assertEqual(len(digest), 64)
            labels.write_text("image.jpg 0\n")
            with self.assertRaisesRegex(ValueError, "fewer"):
                datasets.imagenet_subset(labels)

    def test_coco_first_five_hundred_by_id(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "coco.json"
            data = {
                "images": [
                    {"id": i, "file_name": "{}.jpg".format(i)}
                    for i in range(501, 0, -1)
                ],
                "categories": [{"id": 1}],
                "annotations": [{"image_id": 501}, {"image_id": 1}],
            }
            path.write_text(json.dumps(data))
            samples, subset, _ = datasets.coco_subset(path)
            self.assertEqual([samples[0].image_id, samples[-1].image_id], [1, 500])
            self.assertEqual(subset["annotations"], [{"image_id": 1}])

    def test_timer_median_warmup_and_hwmon_units(self):
        with tempfile.TemporaryDirectory() as directory:
            hw = Path(directory)
            (hw / "temp1_input").write_text("55000\n")
            (hw / "temp1_label").write_text("bus\n")
            (hw / "power1_input").write_text("21500000\n")
            (hw / "power1_label").write_text("total\n")
            ticks = iter([0, 2_000_000, 10_000_000, 14_000_000, 20_000_000, 26_000_000])
            FakeBackend.calls = 0
            result = runner.measure(
                FakeBackend(), b"input", 2, 3, hw, clock=lambda: next(ticks)
            )
            self.assertEqual(FakeBackend.calls, 5)
            self.assertEqual(result["latency ms"], 4)
            self.assertEqual(result["FPS"], 250)
            self.assertEqual(result["temperature C"], 55)
            self.assertEqual(result["card W"], 21.5)

    def test_fake_stacks_end_to_end_and_reject_changed_tensors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.mxq").write_bytes(b"mxq a")
            (root / "b.mxq").write_bytes(b"mxq b")
            tensors = root / "tensors" / "set"
            tensors.mkdir(parents=True)
            (tensors / "first.jpg.f32").write_bytes(array("f", [1]).tobytes())
            (tensors / "second.jpg.f32").write_bytes(array("f", [2]).tobytes())
            info = {"compiler_version": "v1", "compiler_git": "unknown"}
            model = {
                "name": "test",
                "task": "classification",
                "dataset": "imagenet",
                "input_size": "1x1",
                "input_shape": [1, 1],
                "output_elements": 6,
                "tensor_set": "set",
                "preprocessing": "unit-test",
                "ours": dict(info, path="a.mxq"),
                "official": dict(info, path="b.mxq", source="mobilint/test"),
            }
            manifest = root / "models.json"
            manifest.write_text(json.dumps({"schema": 1, "models": [model]}))
            sample_set = (
                [datasets.Sample("first.jpg", 0), datasets.Sample("second.jpg", 1)],
                "abc",
            )
            args = [
                "run",
                "--models",
                str(manifest),
                "--mode",
                "single",
                "--tensor-root",
                str(root / "tensors"),
                "--imagenet-labels",
                str(root / "unused"),
                "--pci-bdf",
                "0000:01:00.0",
                "--hwmon",
                str(root),
                "--warmup",
                "2",
                "--iterations",
                "3",
                "--driver",
                "fake",
                "--driver-version",
                "fake",
            ]
            with (
                mock.patch.object(datasets, "imagenet_subset", return_value=sample_set),
                mock.patch.object(cli.backends, "OpenBackend", FakeBackend),
                mock.patch.object(cli.backends, "OfficialBackend", FakeBackend),
            ):
                self.assertEqual(
                    cli.main(
                        args
                        + [
                            "--stack",
                            "ours",
                            "--library",
                            "fake.so",
                            "--output",
                            str(root / "ours.csv"),
                        ]
                    ),
                    0,
                )
                self.assertEqual(
                    cli.main(
                        args
                        + [
                            "--stack",
                            "official",
                            "--output",
                            str(root / "official.csv"),
                        ]
                    ),
                    0,
                )
                output = report.make_report([root / "ours.csv", root / "official.csv"])
                self.assertIn("test | single", output)
                with (root / "ours.csv").open() as stream:
                    row = next(csv.DictReader(stream))
                self.assertEqual(row["batch"], "1")
                self.assertEqual(row["top1"], "0.5")
                self.assertEqual(row["top5"], "1.0")
                (tensors / "second.jpg.f32").write_bytes(array("f", [3]).tobytes())
                self.assertEqual(
                    cli.main(
                        args
                        + ["--stack", "official", "--output", str(root / "changed.csv")]
                    ),
                    0,
                )
                with self.assertRaisesRegex(ValueError, "tensor sha256"):
                    report.make_report([root / "ours.csv", root / "changed.csv"])

    def test_mode_guard_and_safe_names(self):
        with self.assertRaises(ValueError):
            datasets.safe_name("../secret")
        with self.assertRaises(ValueError):
            datasets.safe_name("/absolute")
        self.assertEqual(runner.hwmon_sample(None), (None, None))

    def test_image_preprocessor_and_detection_with_fake_backend(self):
        class DetectionBackend(FakeBackend):
            def infer(self, prepared):
                return [0, 0, 10, 10, 0.99, 1]

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "one.jpg").write_bytes(b"fake image")
            model = {"task": "detection", "input_shape": [1, 1], "tensor_set": "test"}
            sample = datasets.Sample("one.jpg", image_id=1)
            data = {
                "images": [{"id": 1}],
                "categories": [{"id": 1}],
                "annotations": [
                    {
                        "id": 1,
                        "image_id": 1,
                        "category_id": 1,
                        "bbox": [0, 0, 10, 10],
                        "area": 100,
                        "iscrowd": 0,
                    }
                ],
            }

            def pre(path, selected, config):
                return array("f", [1]).tobytes()

            def load(selected):
                return runner.read_image_tensor(root, selected, model, pre)

            def decode(outputs, selected, config):
                return [
                    {"bbox": outputs[0][:4], "score": outputs[0][4], "category_id": 1}
                ]

            result = runner.evaluate(
                DetectionBackend(), model, [sample], data, load, decode
            )
            self.assertAlmostEqual(result["coco map50-95"], 1.0)
            with self.assertRaisesRegex(ValueError, "float32 bytes"):
                runner.read_image_tensor(root, sample, model, lambda *args: [1])

    def test_hwmon_multiple_matches_require_choice(self):
        with tempfile.TemporaryDirectory() as directory:
            sysroot = Path(directory)
            path = sysroot / "0000:01:00.0" / "hwmon"
            (path / "hwmon1").mkdir(parents=True)
            (path / "hwmon2").mkdir()
            with self.assertRaisesRegex(ValueError, "multiple"):
                runner.find_hwmon("0000:01:00.0", sysroot=sysroot)

    def test_mode_specific_model_provenance_and_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "one.mxq").write_bytes(b"one")
            (root / "two.mxq").write_bytes(b"two")
            model = {
                "name": "model",
                "input_shape": [1, 2, 2],
                "official": {
                    "path": "one.mxq",
                    "source": "mobilint/model",
                    "compiler_version": "one",
                    "compiler_git": "unknown",
                    "by_mode": {
                        "global8": {
                            "path": "two.mxq",
                            "sha256": runner.file_sha256(root / "two.mxq"),
                            "compiler_version": "two",
                            "input_shape": [2, 2],
                        }
                    },
                },
            }
            path, info, digest = runner.artifact(root, model, "official", "global8")
            self.assertEqual(path, (root / "two.mxq").resolve())
            self.assertEqual(info["compiler_version"], "two")
            self.assertEqual(info["sha256"], digest)
            model["official"]["by_mode"]["global8"]["input_shape"] = [3]
            with self.assertRaisesRegex(ValueError, "input_shape"):
                runner.artifact(root, model, "official", "global8")


if __name__ == "__main__":
    unittest.main()
