# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""Minimal pure-Python ONNX protobuf emitter (stdlib + numpy only, zero `onnx` package dependency)."""

import struct
from typing import Iterable, Optional, Sequence

import numpy as np


def _varint(v: int) -> bytes:
    if v < 0:
        v += 1 << 64
    out = bytearray()
    while True:
        b = v & 0x7F
        v >>= 7
        if v:
            out.append(b | 0x80)
        else:
            out.append(b)
            break
    return bytes(out)


def _tag(field: int, wire: int) -> bytes:
    return _varint((field << 3) | wire)


def _bytes_field(field: int, data: bytes) -> bytes:
    return _tag(field, 2) + _varint(len(data)) + data


def _str_field(field: int, s: str) -> bytes:
    return _bytes_field(field, s.encode("utf-8"))


def _int_field(field: int, v: int) -> bytes:
    return _tag(field, 0) + _varint(int(v))


def _float_field(field: int, v: float) -> bytes:
    return _tag(field, 5) + struct.pack("<f", float(v))


def tensor_proto_f32(name: str, arr: np.ndarray) -> bytes:
    a = np.ascontiguousarray(arr, dtype=np.float32)
    parts = [_int_field(1, d) for d in a.shape]
    parts.append(_int_field(2, 1))  # TensorProto.FLOAT
    parts.append(_str_field(8, name))
    parts.append(_bytes_field(9, a.tobytes()))
    return b"".join(parts)


def value_info_f32(name: str, shape: Sequence[int]) -> bytes:
    dims = b"".join(_bytes_field(1, _int_field(1, int(d))) for d in shape)
    tshape = _bytes_field(2, dims)
    ttype = _int_field(1, 1) + tshape
    tp = _bytes_field(1, ttype)
    return _str_field(1, name) + _bytes_field(2, tp)


def attr_int(name: str, value: int) -> bytes:
    return _str_field(1, name) + _int_field(3, int(value)) + _int_field(20, 2)


def attr_float(name: str, value: float) -> bytes:
    return _str_field(1, name) + _float_field(2, float(value)) + _int_field(20, 1)


def attr_ints(name: str, values: Iterable[int]) -> bytes:
    return _str_field(1, name) + b"".join(_int_field(8, int(v)) for v in values) + _int_field(20, 7)


def node_proto(
    op_type: str,
    inputs: Sequence[str],
    outputs: Sequence[str],
    name: str,
    attrs: Sequence[bytes] = (),
) -> bytes:
    parts = [_str_field(1, i) for i in inputs]
    parts += [_str_field(2, o) for o in outputs]
    parts.append(_str_field(3, name))
    parts.append(_str_field(4, op_type))
    parts += [_bytes_field(5, a) for a in attrs]
    return b"".join(parts)


def model_proto(
    graph_name: str,
    inputs: Sequence[bytes],
    outputs: Sequence[bytes],
    initializers: Sequence[bytes],
    nodes: Sequence[bytes],
    *,
    opset: int = 17,
) -> bytes:
    graph = b"".join(
        [_bytes_field(1, n) for n in nodes]
        + [_str_field(2, graph_name)]
        + [_bytes_field(5, t) for t in initializers]
        + [_bytes_field(11, vi) for vi in inputs]
        + [_bytes_field(12, vi) for vi in outputs]
    )
    opset_imp = _str_field(1, "") + _int_field(2, opset)
    return (
        _int_field(1, 8)
        + _str_field(2, "aries-open-suite-hub")
        + _bytes_field(7, graph)
        + _bytes_field(8, opset_imp)
    )


def emit_gemm_onnx(
    weight: np.ndarray,
    bias: Optional[np.ndarray] = None,
    *,
    batch_size: int = 1,
) -> bytes:
    """Emit an ONNX opset-17 `Gemm(transB=1)` protobuf for y = x @ weight^T (+ bias)."""
    w = np.ascontiguousarray(weight, dtype=np.float32)
    if w.ndim != 2:
        raise ValueError(f"aries-gemm: weight must be 2D [out, in], got shape {w.shape}")
    out_features, in_features = w.shape
    inits = [tensor_proto_f32("w0", w)]
    gemm_inputs = ["x", "w0"]
    if bias is not None:
        b = np.ascontiguousarray(bias, dtype=np.float32)
        if b.ndim != 1 or b.shape[0] != out_features:
            raise ValueError(
                f"aries-gemm: bias must be 1D [{out_features}], got shape {b.shape}"
            )
        inits.append(tensor_proto_f32("b0", b))
        gemm_inputs.append("b0")
    node = node_proto("Gemm", gemm_inputs, ["y"], "gemm0", [attr_int("transB", 1)])
    return model_proto(
        "aries_gemm",
        [value_info_f32("x", (batch_size, in_features))],
        [value_info_f32("y", (batch_size, out_features))],
        inits,
        [node],
    )
