# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
import ctypes
from array import array
import struct
import sys
import types
import unittest
from unittest import mock

from bench import backends


class FakeFunction:
    def __init__(self, function):
        self.function = function

    def __call__(self, *args):
        return self.function(*args)


class FakeLibrary:
    def __init__(self, output_count=1):
        self.calls = []
        self.output_count = output_count
        for name, function in {
            "aries_open_rt_version": lambda: b"0.1.fake",
            "aries_open_rt_last_error": lambda: b"fake error",
            "aries_open_rt_inspect_mxq": self.inspect,
            "aries_open_rt_open_device": self.open,
            "aries_open_rt_close": lambda handle: self.calls.append(("close", handle)),
            "aries_open_rt_load_model": self.load,
            "aries_open_rt_unload_model": lambda handle: self.calls.append(
                ("unload", handle)
            ),
            "aries_open_rt_infer_f32": self.infer,
        }.items():
            setattr(self, name, FakeFunction(function))

    def inspect(self, path, checksums, info):
        value = ctypes.cast(info, ctypes.POINTER(backends.MxqInfo)).contents
        value.num_inputs = 1
        value.num_outputs = self.output_count
        return 0

    def open(self, path):
        self.calls.append(("open", path))
        return 17

    def load(self, handle, path, mode):
        self.calls.append(("load", mode))
        return 23

    def infer(self, handle, inputs, input_len, outputs, output_cap, written):
        self.calls.append(("infer", list(inputs)[:input_len]))
        for i in range(output_cap):
            outputs[i] = i + 1
        ctypes.cast(
            written, ctypes.POINTER(ctypes.c_size_t)
        ).contents.value = output_cap
        return 0


class FakeArray:
    def __init__(self, values):
        self.values = values
        self.size = len(values)

    def reshape(self, shape):
        return self

    def tolist(self):
        return self.values


class BackendTests(unittest.TestCase):
    def test_open_ffi_modes_data_and_lifetime(self):
        for mode, expected in backends.MODES.items():
            lib = FakeLibrary()
            with mock.patch.object(backends.ctypes, "CDLL", return_value=lib):
                backend = backends.OpenBackend(
                    "fake.so", "/fake/device", "x.mxq", mode, 3
                )
                prepared = backend.prepare(array("f", [1, 2]).tobytes(), [1, 2])
                self.assertEqual(
                    backend.outputs(backend.infer(prepared)), [[1.0, 2.0, 3.0]]
                )
                self.assertIn(("load", expected), lib.calls)
                self.assertIn(("infer", [1.0, 2.0]), lib.calls)
                backend.close()
                backend.close()
                self.assertEqual(lib.calls[-2:], [("unload", 23), ("close", 17)])

    def test_open_rejects_unsupported_multi_output_before_opening(self):
        lib = FakeLibrary(output_count=2)
        with mock.patch.object(backends.ctypes, "CDLL", return_value=lib):
            with self.assertRaisesRegex(ValueError, "first output"):
                backends.OpenBackend("fake.so", "/fake/device", "x.mxq", "single", 3)
        self.assertEqual(lib.calls, [])

    def test_official_single_and_custom_mode_factory(self):
        events = []

        class Config:
            def set_single_core_mode(self, count, core_ids):
                events.append(("mode", count, core_ids))
                return True

        class Model:
            def __init__(self, path, config):
                events.append(("model", path, config))

            def launch(self, accelerator):
                events.append(("launch", accelerator))

            def infer(self, inputs):
                events.append(("infer", inputs))
                return [FakeArray([1.0, 2.0])]

        runtime = types.SimpleNamespace(
            ModelConfig=Config,
            CoreId=lambda cluster, core: (cluster, core),
            Cluster=types.SimpleNamespace(Cluster0=0),
            Core=types.SimpleNamespace(Core0=0),
            Accelerator=lambda index: ("accelerator", index),
            Model=Model,
        )
        numpy = types.SimpleNamespace(
            frombuffer=lambda raw, dtype: FakeArray([1]), asarray=lambda x: x
        )
        with (
            mock.patch.dict(sys.modules, {"qbruntime": runtime, "numpy": numpy}),
            mock.patch("importlib.metadata.version", return_value="fake-version"),
        ):
            backend = backends.OfficialBackend("x.mxq", "single", 3, 2)
            data = backend.prepare(b"abcd", [1, 1])
            self.assertEqual(backend.outputs(backend.infer(data)), [[1.0, 2.0]])
            self.assertEqual(events[0], ("mode", None, [(0, 0)]))
            self.assertEqual(events[2], ("launch", ("accelerator", 3)))
            backend.close()
            with self.assertRaisesRegex(ValueError, "verified"):
                backends.OfficialBackend("x.mxq", "global8", 0, 2)
            chosen = object()
            backend = backends.OfficialBackend(
                "x.mxq", "global8", 0, 2, lambda q, m: chosen
            )
            self.assertIs(events[-2][2], chosen)
            backend.close()

            backend = backends.OfficialBackend(
                "x.mxq", "single", 0, 2, input_dtype="uint8"
            )
            backend.prepare(array("f", [0, 255]).tobytes(), [1, 2])
            with self.assertRaisesRegex(ValueError, "exact integer"):
                backend.prepare(array("f", [0.5, 256]).tobytes(), [1, 2])
            backend.close()

    def test_official_buffer_with_real_numpy_if_available(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("numpy not installed")

        class Config:
            def set_single_core_mode(self, count, core_ids):
                return True

        class Model:
            def __init__(self, path, config):
                pass

            def launch(self, accelerator):
                pass

            def infer(self, inputs):
                return [np.array([[1.0, 2.0]], dtype=np.float32)]

        runtime = types.SimpleNamespace(
            ModelConfig=Config,
            CoreId=lambda cluster, core: (cluster, core),
            Cluster=types.SimpleNamespace(Cluster0=0),
            Core=types.SimpleNamespace(Core0=0),
            Accelerator=lambda index: object(),
            Model=Model,
        )
        with (
            mock.patch.dict(sys.modules, {"qbruntime": runtime}),
            mock.patch("importlib.metadata.version", return_value="fake-version"),
        ):
            backend = backends.OfficialBackend(
                "x.mxq", "single", 0, 2, input_dtype="uint8", input_shape=[2, 2]
            )
            prepared = backend.prepare(struct.pack("<4f", 0, 1, 254, 255), [1, 2, 2])
            self.assertEqual(prepared.dtype, np.dtype("uint8"))
            self.assertEqual(prepared.shape, (2, 2))
            self.assertEqual(prepared.tolist(), [[0, 1], [254, 255]])
            self.assertEqual(backend.outputs(backend.infer(prepared)), [[1.0, 2.0]])
            backend.close()


if __name__ == "__main__":
    unittest.main()
