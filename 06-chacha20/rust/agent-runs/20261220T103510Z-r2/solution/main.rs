//! ChaCha20 (RFC 8439): encrypt a message. A benchmark, not production crypto: use a vetted library for that.
use std::io::Write;
use std::time::Instant;

// BEGIN ALGORITHM
/// Number of blocks computed together. Each state word is held as a `[u32; LANES]` vector (one lane per
/// block), so the round function is plain lane-wise arithmetic that LLVM maps onto 256-bit SIMD registers.
const LANES: usize = 8;
const BLOCK: usize = 64;
const WIDE: usize = LANES * BLOCK;

type Lanes = [u32; LANES];

/// "expand 32-byte k"
const SIGMA: [u32; 4] = [0x6170_7865, 0x3320_646e, 0x7962_2d32, 0x6b20_6574];

/// The initial ChaCha20 state for one block (RFC 8439, section 2.3), counter word included.
fn initial_state(key: &[u8; 32], counter: u32, nonce: &[u8; 12]) -> [u32; 16] {
    let word = |b: &[u8]| u32::from_le_bytes([b[0], b[1], b[2], b[3]]);
    let mut s = [0u32; 16];
    s[..4].copy_from_slice(&SIGMA);
    for (dst, src) in s[4..12].iter_mut().zip(key.chunks_exact(4)) {
        *dst = word(src);
    }
    s[12] = counter;
    for (dst, src) in s[13..16].iter_mut().zip(nonce.chunks_exact(4)) {
        *dst = word(src);
    }
    s
}

#[inline(always)]
fn add(a: &mut Lanes, b: &Lanes) {
    for (x, y) in a.iter_mut().zip(b) {
        *x = x.wrapping_add(*y);
    }
}

#[inline(always)]
fn xor_rotl(a: &mut Lanes, b: &Lanes, r: u32) {
    for (x, y) in a.iter_mut().zip(b) {
        *x = (*x ^ *y).rotate_left(r);
    }
}

#[inline(always)]
fn quarter_round(s: &mut [Lanes; 16], a: usize, b: usize, c: usize, d: usize) {
    let [mut va, mut vb, mut vc, mut vd] = [s[a], s[b], s[c], s[d]];
    add(&mut va, &vb);
    xor_rotl(&mut vd, &va, 16);
    add(&mut vc, &vd);
    xor_rotl(&mut vb, &vc, 12);
    add(&mut va, &vb);
    xor_rotl(&mut vd, &va, 8);
    add(&mut vc, &vd);
    xor_rotl(&mut vb, &vc, 7);
    [s[a], s[b], s[c], s[d]] = [va, vb, vc, vd];
}

/// Computes the keystream for blocks `counter, counter + 1, ..., counter + LANES - 1` (counter wrapping
/// modulo 2^32) into `out`, block after block.
#[inline(always)]
fn keystream_wide(state: &[u32; 16], counter: u32, out: &mut [u8; WIDE]) {
    let mut init = [[0u32; LANES]; 16];
    for (lanes, &w) in init.iter_mut().zip(state) {
        *lanes = [w; LANES];
    }
    for (i, c) in init[12].iter_mut().enumerate() {
        *c = counter.wrapping_add(i as u32);
    }

    let mut x = init;
    for _ in 0..10 {
        quarter_round(&mut x, 0, 4, 8, 12);
        quarter_round(&mut x, 1, 5, 9, 13);
        quarter_round(&mut x, 2, 6, 10, 14);
        quarter_round(&mut x, 3, 7, 11, 15);
        quarter_round(&mut x, 0, 5, 10, 15);
        quarter_round(&mut x, 1, 6, 11, 12);
        quarter_round(&mut x, 2, 7, 8, 13);
        quarter_round(&mut x, 3, 4, 9, 14);
    }
    for (xw, iw) in x.iter_mut().zip(&init) {
        add(xw, iw);
    }

    // Transpose word-major lanes into block-major little-endian bytes.
    for (lane, block) in out.chunks_exact_mut(BLOCK).enumerate() {
        for (w, bytes) in block.chunks_exact_mut(4).enumerate() {
            bytes.copy_from_slice(&x[w][lane].to_le_bytes());
        }
    }
}

fn xor_into(data: &mut [u8], keystream: &[u8]) {
    for (d, k) in data.iter_mut().zip(keystream) {
        *d ^= k;
    }
}

/// Encrypt (or decrypt) data in place with ChaCha20 (RFC 8439, section 2.4): the keystream blocks for
/// counter, counter + 1, ... XORed into the data.
///
/// The block counter wraps modulo 2^32, as the 32-bit counter word of the state does.
fn xor_stream(key: &[u8; 32], counter: u32, nonce: &[u8; 12], data: &mut [u8]) {
    let state = initial_state(key, counter, nonce);
    let mut keystream = [0u8; WIDE];
    let mut counter = counter;

    let mut chunks = data.chunks_exact_mut(WIDE);
    for chunk in &mut chunks {
        keystream_wide(&state, counter, &mut keystream);
        xor_into(chunk, &keystream);
        counter = counter.wrapping_add(LANES as u32);
    }
    let tail = chunks.into_remainder();
    if !tail.is_empty() {
        keystream_wide(&state, counter, &mut keystream);
        xor_into(tail, &keystream);
    }
}
// END ALGORITHM

fn main() {
    let path = std::env::args().nth(1).expect("usage: main INPUT");
    let mut input = std::fs::read(path).unwrap();
    let (header, data) = input.split_at_mut(48);
    let key: &[u8; 32] = header[..32].try_into().unwrap();
    let nonce: &[u8; 12] = header[32..44].try_into().unwrap();
    let counter = u32::from_le_bytes(header[44..48].try_into().unwrap());

    let start = Instant::now();
    xor_stream(key, counter, nonce, data);
    let elapsed = start.elapsed();

    std::io::stdout().lock().write_all(data).unwrap();
    eprintln!("time_ns={}", elapsed.as_nanos());
}
