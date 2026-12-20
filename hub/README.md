# hub

Mobilint ARIES (MLA100) packages for the Hugging Face [Kernel Hub](https://huggingface.co/docs/kernels), built in the
[kernel-builder](https://huggingface.co/docs/kernels/builder/writing-kernels) layout:

| Project | Hub repository | Module | Purpose |
| --- | --- | --- | --- |
| [`aries-gemm/`](aries-gemm/CARD.md) | [`Xylolabs/aries-gemm`](https://huggingface.co/kernels/Xylolabs/aries-gemm) | `aries_gemm` | INT8/INT4 GEMM `.mxq` v7/v8 compiler, ISA validator, and runner (`mxcc sim` / `aries-rt`) |
| [`aries-fused-mlp/`](aries-fused-mlp/CARD.md) | [`Xylolabs/aries-fused-mlp`](https://huggingface.co/kernels/Xylolabs/aries-fused-mlp) | `aries_fused_mlp` | Fused 2-layer MLP (`Gemm -> Relu -> Gemm`), `Conv+BN+Act`, and `SwiGLU` compiler and runner |
| [`aries-hadamard-quant/`](aries-hadamard-quant/CARD.md) | [`Xylolabs/aries-hadamard-quant`](https://huggingface.co/kernels/Xylolabs/aries-hadamard-quant) | `aries_hadamard_quant` | Standalone PyTorch block Hadamard rotation (`M=64`/`128`) and A8/A16/W4/O8/O16 quantizers |
| [`aries-onnx-pack/`](aries-onnx-pack/CARD.md) | [`Xylolabs/aries-onnx-pack`](https://huggingface.co/kernels/Xylolabs/aries-onnx-pack) | `aries_onnx_pack` | Multi-input ONNX-to-`.mxqpack` (`onnx_pack_v1`) compiler, bundle inspector, and runner |

## Build and stage

Stage all four packages locally without bytecode files:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 hub/upload.py --dry-run --out /tmp/aries-hub-stage
```

With Nix and `kernel-builder` installed, each project directory also carries `build.toml` and `flake.nix`:

```sh
kernel-builder check-config hub/aries-gemm
kernel-builder build-and-copy -L hub/aries-gemm
```

## Tests

Point `LOCAL_KERNELS` at the staged `build/` directory for each package:

```sh
LOCAL_KERNELS=Xylolabs/aries-hadamard-quant=/tmp/aries-hub-stage/aries-hadamard-quant/build \
  pytest -s -p no:cacheprovider hub/aries-hadamard-quant/tests

LOCAL_KERNELS=Xylolabs/aries-gemm=/tmp/aries-hub-stage/aries-gemm/build \
  pytest -s -p no:cacheprovider hub/aries-gemm/tests
```

`aries-hadamard-quant` requires only `torch` and `kernels`. `aries-gemm`, `aries-fused-mlp`, and `aries-onnx-pack`
also use `mxcc` and `aries-rt` (resolved from `MXCC_BIN`, `ARIES_RT_BIN`, `PATH`, or `~/.local/bin`).

## License

Apache License 2.0 (`LICENSE.txt` and `NOTICE.txt` in each package). Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
