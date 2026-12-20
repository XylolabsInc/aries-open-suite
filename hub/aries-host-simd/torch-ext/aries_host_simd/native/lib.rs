// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.
#![allow(dead_code)]

mod mxq_layout;
mod quant;
mod safetensors;
mod simd_ops;

use std::slice::{from_raw_parts, from_raw_parts_mut};

// Buffers are validated and held alive by the Python binding. All writable
// buffers have separate storage from the inputs.
#[unsafe(no_mangle)]
unsafe extern "C" fn dot(a: *const f32, b: *const f32, width: usize) -> f32 {
    let (a, b) = unsafe { (from_raw_parts(a, width), from_raw_parts(b, width)) };
    simd_ops::dot_f32(a, b)
}

#[unsafe(no_mangle)]
unsafe extern "C" fn axpy(y: *mut f32, x: *const f32, n: usize, alpha: f32) {
    let (y, x) = unsafe { (from_raw_parts_mut(y, n), from_raw_parts(x, n)) };
    simd_ops::axpy_f32(y, x, alpha);
}

#[unsafe(no_mangle)]
unsafe extern "C" fn rms_norm(
    x: *const f32,
    weight: *const f32,
    out: *mut f32,
    rows: usize,
    width: usize,
    eps: f32,
) {
    let (x, weight, out) = unsafe {
        (
            from_raw_parts(x, rows * width),
            from_raw_parts(weight, width),
            from_raw_parts_mut(out, rows * width),
        )
    };
    for (row, dest) in x.chunks_exact(width).zip(out.chunks_exact_mut(width)) {
        simd_ops::rms_norm_into(row, weight, eps, dest);
    }
}

#[unsafe(no_mangle)]
unsafe extern "C" fn layer_norm(
    x: *const f32,
    weight: *const f32,
    bias: *const f32,
    out: *mut f32,
    rows: usize,
    width: usize,
    eps: f32,
) {
    let (x, weight, out) = unsafe {
        (
            from_raw_parts(x, rows * width),
            from_raw_parts(weight, width),
            from_raw_parts_mut(out, rows * width),
        )
    };
    let bias = if bias.is_null() {
        None
    } else {
        Some(unsafe { from_raw_parts(bias, width) })
    };
    for (row, dest) in x.chunks_exact(width).zip(out.chunks_exact_mut(width)) {
        simd_ops::layer_norm_into(row, weight, bias, eps, dest);
    }
}

#[unsafe(no_mangle)]
unsafe extern "C" fn rope(
    x: *mut f32,
    cos: *const f32,
    sin: *const f32,
    rows: usize,
    width: usize,
) {
    let (x, cos, sin) = unsafe {
        (
            from_raw_parts_mut(x, rows * width),
            from_raw_parts(cos, width / 2),
            from_raw_parts(sin, width / 2),
        )
    };
    for row in x.chunks_exact_mut(width) {
        simd_ops::rope_apply_head_inplace(row, cos, sin);
    }
}

#[unsafe(no_mangle)]
unsafe extern "C" fn geglu(gate: *const f32, up: *const f32, out: *mut f32, n: usize) {
    let (gate, up, out) = unsafe {
        (
            from_raw_parts(gate, n),
            from_raw_parts(up, n),
            from_raw_parts_mut(out, n),
        )
    };
    simd_ops::geglu_into(gate, up, out);
}

#[unsafe(no_mangle)]
unsafe extern "C" fn swiglu(gate: *const f32, up: *const f32, out: *mut f32, n: usize) {
    let (gate, up, out) = unsafe {
        (
            from_raw_parts(gate, n),
            from_raw_parts(up, n),
            from_raw_parts_mut(out, n),
        )
    };
    simd_ops::swiglu_into(gate, up, out);
}

#[unsafe(no_mangle)]
unsafe extern "C" fn softmax(x: *mut f32, rows: usize, width: usize) {
    let x = unsafe { from_raw_parts_mut(x, rows * width) };
    for row in x.chunks_exact_mut(width) {
        simd_ops::softmax_inplace(row);
    }
}

#[unsafe(no_mangle)]
unsafe extern "C" fn fwht(x: *mut f32, n: usize, block_size: usize) {
    let x = unsafe { from_raw_parts_mut(x, n) };
    simd_ops::fwht_blocks_inplace(x, block_size);
}

#[unsafe(no_mangle)]
unsafe extern "C" fn gqa_decode(
    q: *const f32,
    k: *const f32,
    v: *const f32,
    out: *mut f32,
    q_heads: usize,
    kv_heads: usize,
    stride: usize,
    seq_len: usize,
    width: usize,
    scale: f32,
    softcap: f32,
) {
    let kv_len = kv_heads * stride * width;
    let (q, k, v, out) = unsafe {
        (
            from_raw_parts(q, q_heads * width),
            from_raw_parts(k, kv_len),
            from_raw_parts(v, kv_len),
            from_raw_parts_mut(out, q_heads * width),
        )
    };
    let mut scratch = Vec::new();
    simd_ops::gqa_attention_decode_into(
        q,
        k,
        v,
        q_heads,
        kv_heads,
        stride,
        seq_len,
        width,
        scale,
        (softcap != 0.0).then_some(softcap),
        out,
        &mut scratch,
    );
}

#[unsafe(no_mangle)]
unsafe extern "C" fn gdn_step(
    q: *const f32,
    k: *const f32,
    v: *const f32,
    state: *mut f32,
    out: *mut f32,
    width: usize,
    alpha: f32,
    beta: f32,
    eps: f32,
) {
    let (q, k, v, state, out) = unsafe {
        (
            from_raw_parts(q, width),
            from_raw_parts(k, width),
            from_raw_parts(v, width),
            from_raw_parts_mut(state, width * width),
            from_raw_parts_mut(out, width),
        )
    };
    simd_ops::gdn_recurrent_step_into(q, k, v, state, alpha, beta, width, eps, out);
}

#[unsafe(no_mangle)]
unsafe extern "C" fn quantize_i8(
    x: *const f32,
    scales: *const f32,
    out: *mut u8,
    n: usize,
    channels: usize,
    zero_point: i32,
) {
    let (x, scales, out) = unsafe {
        (
            from_raw_parts(x, n),
            from_raw_parts(scales, channels),
            from_raw_parts_mut(out, n),
        )
    };
    quant::quantize_f32_to_i8(x, scales, zero_point, out);
}

#[unsafe(no_mangle)]
unsafe extern "C" fn dequantize_i8(
    x: *const u8,
    scales: *const f32,
    out: *mut f32,
    n: usize,
    channels: usize,
    zero_point: i32,
) {
    let (x, scales, out) = unsafe {
        (
            from_raw_parts(x, n),
            from_raw_parts(scales, channels),
            from_raw_parts_mut(out, n),
        )
    };
    quant::dequantize_i8_to_f32_into(x, scales, zero_point, out);
}

#[unsafe(no_mangle)]
unsafe extern "C" fn pack_f16(x: *const f32, out: *mut u8, n: usize) {
    let (x, out) = unsafe { (from_raw_parts(x, n), from_raw_parts_mut(out, n * 2)) };
    quant::pack_f32_to_f16(x, out);
}

#[unsafe(no_mangle)]
unsafe extern "C" fn unpack_f16(x: *const u8, out: *mut f32, n: usize) {
    let (x, out) = unsafe { (from_raw_parts(x, n * 2), from_raw_parts_mut(out, n)) };
    quant::unpack_f16_to_f32_into(x, out);
}
