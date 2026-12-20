# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""Tests for Xylolabs/onnx-pack-Mobilint-ARIES loaded via kernels.get_kernel."""

import kernels
import pytest
import torch

REPO = "Xylolabs/onnx-pack-Mobilint-ARIES"
op = kernels.get_kernel(REPO, version=1, backend="cpu", trust_remote_code=[REPO])


def _cos(y: torch.Tensor, r: torch.Tensor) -> float:
    return torch.nn.functional.cosine_similarity(y.double().flatten(), r.double().flatten(), dim=0).item()


@pytest.mark.parametrize("bits,mode", [(8, "global8"), (4, "single")])
def test_multi_input_compile_inspect_run(bits, mode):
    g = torch.Generator().manual_seed(70 + bits)
    wa = torch.randn(64, 64, generator=g) * 0.1
    ba = torch.randn(64, generator=g) * 0.05
    wb = torch.randn(64, 64, generator=g) * 0.1
    bb = torch.randn(64, generator=g) * 0.05
    wo = torch.randn(64, 64, generator=g) * 0.1
    bo = torch.randn(64, generator=g) * 0.05
    onnx_bytes = op.emit_multi_input_mlp_onnx(wa, wb, wo, ba, bb, bo)

    calib_a = torch.randn(16, 64, generator=g)
    calib_b = torch.randn(16, 64, generator=g)
    xa = torch.randn(1, 64, generator=g)
    xb = torch.randn(1, 64, generator=g)

    with op.compile_onnx_pack(
        onnx_bytes, calib=[calib_a, calib_b], bits=bits, mode=mode
    ) as pack:
        assert pack.input_shapes == [[1, 64], [1, 64]]
        assert pack.output_shapes == [[1, 64]]
        assert pack.summary["npu_subgraphs"] == 3
        assert pack.summary["npu_mac_pct"] == pytest.approx(100.0)

        meta = op.validate_pack(pack)
        assert meta["verified"] is not None

        outs_sim, m_sim = op.run(pack, [xa, xb], backend="cpu-sim", return_metrics=True)
        assert len(outs_sim) == 1 and outs_sim[0].shape == (1, 64)
        assert m_sim["backend"] == "cpu-sim" and m_sim["npu_subgraphs"] == 3

        h_ref = torch.relu(
            xa.double() @ wa.double().T + ba.double() + xb.double() @ wb.double().T + bb.double()
        )
        y_ref = h_ref @ wo.double().T + bo.double()
        cos = _cos(outs_sim[0], y_ref)
        print(f"ok aries-onnx-pack bits={bits} mode={mode}: cos={cos:.6f}", flush=True)
        assert cos > (0.995 if bits == 8 else 0.96), cos

        outs_mock, m_mock = op.run(pack, [xa, xb], backend="mock", return_metrics=True)
        assert len(outs_mock) == 1 and m_mock["backend"] == "mock"


def test_refusals():
    with pytest.raises(ValueError):
        op.compile_onnx_pack(b"", bits=3)
    with pytest.raises(ValueError):
        op.compile_onnx_pack(b"", mode="multi")
    with pytest.raises(ValueError):
        op.run("missing.mxqpack", backend="bogus")
