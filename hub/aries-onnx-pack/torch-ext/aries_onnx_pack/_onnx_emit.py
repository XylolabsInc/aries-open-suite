# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""Minimal pure-Python multi-input ONNX protobuf emitter (stdlib + numpy only)."""

from typing import Optional, Sequence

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


def _tensor_proto_f32(name: str, arr: np.ndarray) -> bytes:
    a = np.ascontiguousarray(arr, dtype=np.float32)
    parts = [_int_field(1, d) for d in a.shape]
    parts.append(_int_field(2, 1))
    parts.append(_str_field(8, name))
    parts.append(_bytes_field(9, a.tobytes()))
    return b"".join(parts)


def _value_info_f32(name: str, shape: Sequence[int]) -> bytes:
    dims = b"".join(_bytes_field(1, _int_field(1, int(d))) for d in shape)
    tshape = _bytes_field(2, dims)
    ttype = _int_field(1, 1) + tshape
    tp = _bytes_field(1, ttype)
    return _str_field(1, name) + _bytes_field(2, tp)


def _attr_int(name: str, value: int) -> bytes:
    return _str_field(1, name) + _int_field(3, int(value)) + _int_field(20, 2)


def _node_proto(op_type: str, inputs: Sequence[str], outputs: Sequence[str], name: str, attrs=()) -> bytes:
    parts = [_str_field(1, i) for i in inputs]
    parts += [_str_field(2, o) for o in outputs]
    parts.append(_str_field(3, name))
    parts.append(_str_field(4, op_type))
    parts += [_bytes_field(5, a) for a in attrs]
    return b"".join(parts)


def emit_multi_input_mlp_onnx(
    w_a: np.ndarray,
    w_b: np.ndarray,
    w_out: np.ndarray,
    b_a: Optional[np.ndarray] = None,
    b_b: Optional[np.ndarray] = None,
    b_out: Optional[np.ndarray] = None,
) -> bytes:
    """Emit a 2-input ONNX graph: `y = relu(xa @ w_a^T + b_a + xb @ w_b^T + b_b) @ w_out^T + b_out`."""
    wa = np.ascontiguousarray(w_a, dtype=np.float32)
    wb = np.ascontiguousarray(w_b, dtype=np.float32)
    wo = np.ascontiguousarray(w_out, dtype=np.float32)
    h, in_a = wa.shape
    hb, in_b = wb.shape
    out_d, ho = wo.shape
    if hb != h or ho != h:
        raise ValueError(f"aries-onnx-pack: hidden dims mismatch ({h}, {hb}, {ho})")

    inits = [_tensor_proto_f32("wa", wa), _tensor_proto_f32("wb", wb), _tensor_proto_f32("wo", wo)]
    in_fa, in_fb, in_fo = ["xa", "wa"], ["xb", "wb"], ["r", "wo"]
    if b_a is not None:
        inits.append(_tensor_proto_f32("ba", np.ascontiguousarray(b_a, dtype=np.float32)))
        in_fa.append("ba")
    if b_b is not None:
        inits.append(_tensor_proto_f32("bb", np.ascontiguousarray(b_b, dtype=np.float32)))
        in_fb.append("bb")
    if b_out is not None:
        inits.append(_tensor_proto_f32("bo", np.ascontiguousarray(b_out, dtype=np.float32)))
        in_fo.append("bo")

    nodes = [
        _node_proto("Gemm", in_fa, ["ha"], "fa", [_attr_int("transB", 1)]),
        _node_proto("Gemm", in_fb, ["hb"], "fb", [_attr_int("transB", 1)]),
        _node_proto("Add", ["ha", "hb"], ["h"], "add0"),
        _node_proto("Relu", ["h"], ["r"], "relu0"),
        _node_proto("Gemm", in_fo, ["y"], "fo", [_attr_int("transB", 1)]),
    ]
    graph = b"".join(
        [_bytes_field(1, n) for n in nodes]
        + [_str_field(2, "aries_multi_input_mlp")]
        + [_bytes_field(5, t) for t in inits]
        + [_bytes_field(11, _value_info_f32("xa", (1, in_a)))]
        + [_bytes_field(11, _value_info_f32("xb", (1, in_b)))]
        + [_bytes_field(12, _value_info_f32("y", (1, out_d)))]
    )
    opset_imp = _str_field(1, "") + _int_field(2, 17)
    return (
        _int_field(1, 8)
        + _str_field(2, "aries-open-suite-hub")
        + _bytes_field(7, graph)
        + _bytes_field(8, opset_imp)
    )
