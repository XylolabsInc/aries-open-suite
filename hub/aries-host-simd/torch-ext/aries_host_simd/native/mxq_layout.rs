// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
// Copied by sync.py.

pub struct ScatterGatherMap {
    pub src_offsets: Vec<u32>,
    pub lengths: Vec<u32>,
    pub dst_offsets: Vec<u32>,
}

impl ScatterGatherMap {
    pub fn max_src_end(&self) -> usize {
        self.src_offsets
            .iter()
            .zip(self.lengths.iter())
            .map(|(&s, &l)| (s as usize).saturating_add(l as usize))
            .max()
            .unwrap_or(0)
    }

    pub fn max_dst_end(&self) -> usize {
        self.dst_offsets
            .iter()
            .zip(self.lengths.iter())
            .map(|(&d, &l)| (d as usize).saturating_add(l as usize))
            .max()
            .unwrap_or(0)
    }

    /// Copy slices from `src` to `dst` using `(src_offsets, lengths, dst_offsets)`.
    pub fn apply(&self, src: &[u8], dst: &mut [u8]) {
        for ((&so, &len), &doff) in self
            .src_offsets
            .iter()
            .zip(self.lengths.iter())
            .zip(self.dst_offsets.iter())
        {
            let s = so as usize;
            let d = doff as usize;
            let l = len as usize;
            if s.saturating_add(l) <= src.len() && d.saturating_add(l) <= dst.len() {
                dst[d..d + l].copy_from_slice(&src[s..s + l]);
            }
        }
    }
}
