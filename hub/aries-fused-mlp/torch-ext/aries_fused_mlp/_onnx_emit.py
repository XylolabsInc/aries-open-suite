# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""Minimal pure-Python ONNX protobuf emitter for fused MLP, SwiGLU, and Conv+BN+Act blocks."""

import struct
from typing import Iterable, Optional, Sequence, Tuple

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
    parts.append(_int_field(2, 1))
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


def _act_nodes(in_name: str, out_name: str, activation: str, prefix: str) -> list[bytes]:
    if activation == "relu":
        return [node_proto("Relu", [in_name], [out_name], f"{prefix}_relu")]
    if activation == "silu":
        sig = f"{prefix}_sig"
        return [
            node_proto("Sigmoid", [in_name], [sig], f"{prefix}_sigmoid"),
            node_proto("Mul", [in_name, sig], [out_name], f"{prefix}_silu"),
        ]
    raise ValueError(f"aries-fused-mlp: unsupported activation {activation!r}; expected 'relu' or 'silu'")


def emit_mlp_onnx(
    w1: np.ndarray,
    w2: np.ndarray,
    b1: Optional[np.ndarray] = None,
    b2: Optional[np.ndarray] = None,
    *,
    activation: str = "relu",
    batch_size: int = 1,
) -> bytes:
    """Emit a 2-layer MLP (`Gemm -> Act -> Gemm`) ONNX protobuf."""
    w1a = np.ascontiguousarray(w1, dtype=np.float32)
    w2a = np.ascontiguousarray(w2, dtype=np.float32)
    hidden, in_features = w1a.shape
    out_features, h2 = w2a.shape
    if h2 != hidden:
        raise ValueError(f"aries-fused-mlp: w1 hidden {hidden} != w2 in_features {h2}")

    inits = [tensor_proto_f32("w1", w1a)]
    fc1_in = ["x", "w1"]
    if b1 is not None:
        inits.append(tensor_proto_f32("b1", np.ascontiguousarray(b1, dtype=np.float32)))
        fc1_in.append("b1")
    inits.append(tensor_proto_f32("w2", w2a))
    fc2_in = ["a1", "w2"]
    if b2 is not None:
        inits.append(tensor_proto_f32("b2", np.ascontiguousarray(b2, dtype=np.float32)))
        fc2_in.append("b2")

    nodes = [node_proto("Gemm", fc1_in, ["h1"], "fc1", [attr_int("transB", 1)])]
    nodes.extend(_act_nodes("h1", "a1", activation, "act1"))
    nodes.append(node_proto("Gemm", fc2_in, ["y"], "fc2", [attr_int("transB", 1)]))
    return model_proto(
        "aries_fused_mlp",
        [value_info_f32("x", (batch_size, in_features))],
        [value_info_f32("y", (batch_size, out_features))],
        inits,
        nodes,
    )


def emit_swiglu_onnx(
    w_gate: np.ndarray,
    w_up: np.ndarray,
    w_down: np.ndarray,
    *,
    seq_len: int = 1,
) -> bytes:
    """Emit SwiGLU ONNX matching `mxcc-ir` SwiGLU SSA fusion: `silu(x @ Wg^T) * (x @ Wu^T) @ Wd^T`."""
    wg = np.ascontiguousarray(w_gate, dtype=np.float32)
    wu = np.ascontiguousarray(w_up, dtype=np.float32)
    wd = np.ascontiguousarray(w_down, dtype=np.float32)
    ffn, hidden = wg.shape
    if wu.shape != (ffn, hidden):
        raise ValueError(f"aries-fused-mlp: w_up {wu.shape} must match w_gate {wg.shape}")
    out_dim, wd_in = wd.shape
    if wd_in != ffn:
        raise ValueError(f"aries-fused-mlp: w_down in_features {wd_in} != ffn {ffn}")

    inits = [
        tensor_proto_f32("w_gate", np.ascontiguousarray(wg.T)),
        tensor_proto_f32("w_up", np.ascontiguousarray(wu.T)),
        tensor_proto_f32("w_down", np.ascontiguousarray(wd.T)),
    ]
    nodes = [
        node_proto("MatMul", ["x", "w_gate"], ["gate_raw"], "gate_proj"),
        node_proto("Sigmoid", ["gate_raw"], ["gate_sig"], "gate_sigmoid"),
        node_proto("Mul", ["gate_raw", "gate_sig"], ["gate_act"], "gate_silu"),
        node_proto("MatMul", ["x", "w_up"], ["up_raw"], "up_proj"),
        node_proto("Mul", ["gate_act", "up_raw"], ["ffn_hid"], "swiglu_mul"),
        node_proto("MatMul", ["ffn_hid", "w_down"], ["y"], "down_proj"),
    ]
    return model_proto(
        "aries_swiglu",
        [value_info_f32("x", (1, seq_len, hidden))],
        [value_info_f32("y", (1, seq_len, out_dim))],
        inits,
        nodes,
    )


def emit_conv_bn_act_onnx(
    weight: np.ndarray,
    bias: Optional[np.ndarray] = None,
    *,
    bn_scale: Optional[np.ndarray] = None,
    bn_bias: Optional[np.ndarray] = None,
    bn_mean: Optional[np.ndarray] = None,
    bn_var: Optional[np.ndarray] = None,
    eps: float = 1e-5,
    activation: str = "relu",
    input_hw: Tuple[int, int] = (8, 8),
    strides: Tuple[int, int] = (1, 1),
    pads: Tuple[int, int, int, int] = (1, 1, 1, 1),
) -> Tuple[bytes, Tuple[int, int, int, int]]:
    """Emit `Conv -> BatchNormalization -> Act` ONNX protobuf and return `(onnx_bytes, out_shape)`."""
    w = np.ascontiguousarray(weight, dtype=np.float32)
    oc, ic, kh, kw = w.shape
    ih, iw = input_hw
    sh, sw = strides
    pt, pl, pb, pr = pads
    oh = (ih + pt + pb - kh) // sh + 1
    ow = (iw + pl + pr - kw) // sw + 1

    inits = [tensor_proto_f32("conv_w", w)]
    conv_in = ["x", "conv_w"]
    if bias is not None:
        inits.append(tensor_proto_f32("conv_b", np.ascontiguousarray(bias, dtype=np.float32)))
        conv_in.append("conv_b")

    nodes = [
        node_proto(
            "Conv",
            conv_in,
            ["c0"],
            "conv0",
            [
                attr_ints("kernel_shape", (kh, kw)),
                attr_ints("strides", (sh, sw)),
                attr_ints("pads", (pt, pl, pb, pr)),
            ],
        )
    ]

    cur = "c0"
    if any(p is not None for p in (bn_scale, bn_bias, bn_mean, bn_var)):
        s = np.ones((oc,), dtype=np.float32) if bn_scale is None else np.ascontiguousarray(bn_scale, dtype=np.float32)
        b = np.zeros((oc,), dtype=np.float32) if bn_bias is None else np.ascontiguousarray(bn_bias, dtype=np.float32)
        m = np.zeros((oc,), dtype=np.float32) if bn_mean is None else np.ascontiguousarray(bn_mean, dtype=np.float32)
        v = np.ones((oc,), dtype=np.float32) if bn_var is None else np.ascontiguousarray(bn_var, dtype=np.float32)
        inits.extend(
            [
                tensor_proto_f32("bn_s", s),
                tensor_proto_f32("bn_b", b),
                tensor_proto_f32("bn_m", m),
                tensor_proto_f32("bn_v", v),
            ]
        )
        nodes.append(
            node_proto(
                "BatchNormalization",
                [cur, "bn_s", "bn_b", "bn_m", "bn_v"],
                ["bn0"],
                "bn0",
                [attr_float("epsilon", eps)],
            )
        )
        cur = "bn0"

    if activation != "none":
        nodes.extend(_act_nodes(cur, "y", activation, "act0"))
    else:
        # Rename last output to y directly
        nodes[-1] = node_proto(
            "BatchNormalization" if cur == "bn0" else "Conv",
            [cur if cur != "bn0" else "c0", "bn_s", "bn_b", "bn_m", "bn_v"] if cur == "bn0" else conv_in,
            ["y"],
            "bn0" if cur == "bn0" else "conv0",
            [attr_float("epsilon", eps)]
            if cur == "bn0"
            else [
                attr_ints("kernel_shape", (kh, kw)),
                attr_ints("strides", (sh, sw)),
                attr_ints("pads", (pt, pl, pb, pr)),
            ],
        )

    out_shape = (1, oc, oh, ow)
    return (
        model_proto(
            "aries_conv_bn_act",
            [value_info_f32("x", (1, ic, ih, iw))],
            [value_info_f32("y", out_shape)],
            inits,
            nodes,
        ),
        out_shape,
    )
