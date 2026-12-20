# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""Runtime adapters. Imports of the official package are confined to its adapter."""

from array import array
import ctypes
import importlib.metadata
import math
import os
import sys


MODES = {"single": 1, "multi": 2, "global4": 3, "global8": 4}


class MxqInfo(ctypes.Structure):
    _fields_ = [
        ("format_version", ctypes.c_uint16),
        ("num_inputs", ctypes.c_uint16),
        ("num_outputs", ctypes.c_uint16),
        ("num_kv_caches", ctypes.c_uint16),
        ("model_tag_id", ctypes.c_uint32),
        ("static_blob_count", ctypes.c_uint32),
        ("instruction_blob_count", ctypes.c_uint32),
        ("file_size", ctypes.c_uint64),
        ("ddr_required_bytes", ctypes.c_uint64),
    ]


class OpenBackend:
    def __init__(self, library_path, device_path, model_path, mode, output_elements):
        self.lib = ctypes.CDLL(str(library_path))
        lib = self.lib
        lib.aries_open_rt_version.restype = ctypes.c_char_p
        lib.aries_open_rt_last_error.restype = ctypes.c_char_p
        lib.aries_open_rt_inspect_mxq.argtypes = [
            ctypes.c_char_p,
            ctypes.c_int32,
            ctypes.POINTER(MxqInfo),
        ]
        lib.aries_open_rt_inspect_mxq.restype = ctypes.c_int32
        lib.aries_open_rt_open_device.argtypes = [ctypes.c_char_p]
        lib.aries_open_rt_open_device.restype = ctypes.c_void_p
        lib.aries_open_rt_close.argtypes = [ctypes.c_void_p]
        lib.aries_open_rt_load_model.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_int32,
        ]
        lib.aries_open_rt_load_model.restype = ctypes.c_void_p
        lib.aries_open_rt_unload_model.argtypes = [ctypes.c_void_p]
        lib.aries_open_rt_infer_f32.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_float),
            ctypes.c_size_t,
            ctypes.POINTER(ctypes.c_float),
            ctypes.c_size_t,
            ctypes.POINTER(ctypes.c_size_t),
        ]
        lib.aries_open_rt_infer_f32.restype = ctypes.c_int32
        self.rt = self.model = None
        self.output_elements = output_elements
        self.output = (ctypes.c_float * output_elements)()
        info = MxqInfo()
        path = os.fsencode(model_path)
        if lib.aries_open_rt_inspect_mxq(path, 0, ctypes.byref(info)) != 0:
            self._error("inspect model")
        if info.num_inputs != 1 or info.num_outputs != 1:
            raise ValueError(
                "open C ABI exposes one input and only the first output; model must declare exactly one of each"
            )
        self.version = lib.aries_open_rt_version().decode("utf-8")
        self.rt = lib.aries_open_rt_open_device(os.fsencode(device_path))
        if not self.rt:
            self._error("open device")
        self.model = lib.aries_open_rt_load_model(self.rt, path, MODES[mode])
        if not self.model:
            try:
                self._error("load model")
            finally:
                self.close()

    def _error(self, operation):
        message = self.lib.aries_open_rt_last_error()
        raise RuntimeError(
            "{}: {}".format(
                operation,
                message.decode("utf-8", "replace") if message else "unknown error",
            )
        )

    def prepare(self, raw, shape):
        del shape
        values = array("f")
        values.frombytes(raw)
        if sys.byteorder != "little":
            values.byteswap()
        # Keep both the array and ctypes view alive for the duration of inference.
        return values, (ctypes.c_float * len(values)).from_buffer(values)

    def infer(self, prepared):
        values, data = prepared
        written = ctypes.c_size_t()
        rc = self.lib.aries_open_rt_infer_f32(
            self.model,
            data,
            len(values),
            self.output,
            self.output_elements,
            ctypes.byref(written),
        )
        if rc:
            self._error("inference")
        if written.value != self.output_elements:
            raise ValueError("runtime output length differs from manifest")
        return self.output

    def outputs(self, result):
        return [list(result)]

    def close(self):
        if self.model:
            self.lib.aries_open_rt_unload_model(self.model)
            self.model = None
        if self.rt:
            self.lib.aries_open_rt_close(self.rt)
            self.rt = None


class OfficialBackend:
    def __init__(
        self,
        model_path,
        mode,
        device_index,
        output_elements,
        config_factory=None,
        input_dtype="float32",
        input_shape=None,
    ):
        # The distribution's import name and basic calls are documented on PyPI.
        import numpy as np
        import qbruntime

        self.np = np
        self.output_elements = output_elements
        self.input_dtype = input_dtype
        self.input_shape = input_shape
        if config_factory is not None:
            config = config_factory(qbruntime, mode)
            if config is None:
                raise ValueError(
                    "official mode factory must return a model configuration"
                )
        elif mode == "single":
            # Public Mobilint image-classification tutorial pins Cluster0/Core0.
            config = qbruntime.ModelConfig()
            result = config.set_single_core_mode(
                None,
                [qbruntime.CoreId(qbruntime.Cluster.Cluster0, qbruntime.Core.Core0)],
            )
            if result is False:
                raise RuntimeError("official runtime refused single-core configuration")
        else:
            raise ValueError(
                "official {} mode needs a verified --official-config factory".format(
                    mode
                )
            )
        self.accelerator = qbruntime.Accelerator(device_index)
        self.model = qbruntime.Model(str(model_path), config)
        self.model.launch(self.accelerator)
        try:
            self.version = importlib.metadata.version("mobilint-qb-runtime")
        except importlib.metadata.PackageNotFoundError:
            self.version = "unknown"

    def prepare(self, raw, shape):
        shape = self.input_shape or shape
        if self.input_dtype == "uint8":
            values = array("f")
            values.frombytes(raw)
            if sys.byteorder != "little":
                values.byteswap()
            if any(
                not math.isfinite(v) or v < 0 or v > 255 or not v.is_integer()
                for v in values
            ):
                raise ValueError(
                    "uint8 official input requires exact integer values from 0 through 255"
                )
            return self.np.frombuffer(
                bytearray(int(v) for v in values), dtype="uint8"
            ).reshape(shape)
        return self.np.frombuffer(bytearray(raw), dtype="<f4").reshape(shape)

    def infer(self, prepared):
        return self.model.infer([prepared])

    def outputs(self, result):
        if not isinstance(result, (list, tuple)) or len(result) != 1:
            raise ValueError("comparison requires exactly one output tensor")
        values = self.np.asarray(result[0]).reshape(-1)
        if values.size != self.output_elements:
            raise ValueError("official runtime output length differs from manifest")
        return [values.tolist()]

    def close(self):
        # The public PyPI example does not specify an explicit release method.
        self.model = None
        self.accelerator = None
