# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
"""Copy the standalone SIMD kernels from the runtime submodule."""

import argparse
from pathlib import Path
import re

PROJECT = Path(__file__).resolve().parent
RUNTIME = PROJECT.parents[1] / "runtime"
RT = Path("crates/aries-rt/src")
TARGET = PROJECT / "torch-ext/aries_host_simd/native"
HEADER = """// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
// Copied by sync.py.

"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=RUNTIME)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rt = args.runtime / RT
    quant = (rt / "quant.rs").read_text()
    mxq = (args.runtime / "crates/aries-mxq/src/model.rs").read_text()
    safetensors = (rt / "safetensors.rs").read_text()
    layout = re.search(r"^pub struct ScatterGatherMap \{.*?^impl ScatterGatherMap \{.*?^}", mxq, re.M | re.S)
    half_decode = re.search(r"^pub fn f16_to_f32\(.*?^}", safetensors, re.M | re.S)
    if layout is None or half_decode is None or "use aries_mxq::ScatterGatherMap;" not in quant:
        raise ValueError("quantization dependencies differ from the runtime package layout")
    files = {
        "simd_ops.rs": (rt / "simd_ops.rs").read_text(),
        "quant.rs": quant.replace("use aries_mxq::ScatterGatherMap;", "use crate::mxq_layout::ScatterGatherMap;"),
        "mxq_layout.rs": HEADER + layout[0] + "\n",
        "safetensors.rs": HEADER + half_decode[0] + "\n",
    }
    for name, expected in files.items():
        target = TARGET / name
        if args.check:
            if target.read_text() != expected:
                parser.exit(1, f"{name} differs from the runtime submodule\n")
        else:
            target.write_text(expected)


if __name__ == "__main__":
    main()
