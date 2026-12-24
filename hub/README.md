# hub

Mobilint ARIES (MLA100) packages for the Hugging Face [Kernel Hub](https://huggingface.co/docs/kernels), built in the
[kernel-builder](https://huggingface.co/docs/kernels/builder/writing-kernels) layout:

| Project | Hub repository | Module | Purpose |
| --- | --- | --- | --- |
| [`aries-gemm/`](aries-gemm/CARD.md) | [`Xylolabs/gemm-Mobilint-ARIES`](https://huggingface.co/kernels/Xylolabs/gemm-Mobilint-ARIES) | `aries_gemm` | INT8/INT4 GEMM `.mxq` v7/v8 compiler, validator, and host simulation (`mxcc sim`) |
| [`aries-fused-mlp/`](aries-fused-mlp/CARD.md) | [`Xylolabs/fused-mlp-Mobilint-ARIES`](https://huggingface.co/kernels/Xylolabs/fused-mlp-Mobilint-ARIES) | `aries_fused_mlp` | Fused 2-layer MLP (`Gemm -> Relu -> Gemm`), `Conv+BN+Act`, and `SwiGLU` compiler and host simulation |
| [`aries-hadamard-quant/`](aries-hadamard-quant/CARD.md) | [`Xylolabs/hadamard-quant-Mobilint-ARIES`](https://huggingface.co/kernels/Xylolabs/hadamard-quant-Mobilint-ARIES) | `aries_hadamard_quant` | Standalone PyTorch block Hadamard rotation (`M=64`/`128`) and A8/A16/W4/O8/O16 quantizers |
| [`aries-onnx-pack/`](aries-onnx-pack/CARD.md) | [`Xylolabs/onnx-pack-Mobilint-ARIES`](https://huggingface.co/kernels/Xylolabs/onnx-pack-Mobilint-ARIES) | `aries_onnx_pack` | Multi-input ONNX-to-`.mxqpack` (`onnx_pack_v1`) compiler, bundle inspector, and runner |
| [`aries-host-simd/`](aries-host-simd/CARD.md) | [Xylolabs/host-simd-Mobilint-ARIES](https://huggingface.co/kernels/Xylolabs/host-simd-Mobilint-ARIES) | `aries_host_simd` | Native CPU math, FWHT, grouped-query decode, and the Gated DeltaNet step |

## Build and stage

Stage all five packages locally:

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
LOCAL_KERNELS=Xylolabs/hadamard-quant-Mobilint-ARIES=/tmp/aries-hub-stage/aries-hadamard-quant/build \
  pytest -s -p no:cacheprovider hub/aries-hadamard-quant/tests

LOCAL_KERNELS=Xylolabs/gemm-Mobilint-ARIES=/tmp/aries-hub-stage/aries-gemm/build \
  pytest -s -p no:cacheprovider hub/aries-gemm/tests
```

`aries-hadamard-quant` requires only `torch` and `kernels`. `aries-gemm`, `aries-fused-mlp`, and `aries-onnx-pack`
also use `mxcc` (resolved from `MXCC_BIN`, `PATH`, or `~/.local/bin`). `aries-onnx-pack` runs its packs with `aries-rt` (`ARIES_RT_BIN`).

The `aries-host-simd` project uses Rust 1.100 or later. To refresh the bundled Rust sources, initialize the submodules and run `python3 hub/aries-host-simd/sync.py` from the suite root. Add `--check` to compare them without writing files.

## License

Apache License 2.0 (`LICENSE.txt` and `NOTICE.txt` in each package). Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
