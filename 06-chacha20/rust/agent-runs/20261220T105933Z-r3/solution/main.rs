//! ChaCha20 (RFC 8439): encrypt a message. A benchmark, not production crypto: use a vetted library for that.
use std::io::Write;
use std::time::Instant;

// BEGIN ALGORITHM
const BLOCK_LEN: usize = 64;
/// Number of blocks computed together. Each state word is held as a `[u32; LANES]` row, one lane per
/// block, so the round function is plain lane-wise arithmetic that the compiler maps onto vector registers.
const LANES: usize = 8;
const WIDE_LEN: usize = BLOCK_LEN * LANES;

/// "expand 32-byte k" as little-endian words.
const SIGMA: [u32; 4] = [0x6170_7865, 0x3320_646e, 0x7962_2d32, 0x6b20_6574];

/// The initial ChaCha20 state (RFC 8439, section 2.3) with the counter word left at zero.
fn initial_state(key: &[u8; 32], nonce: &[u8; 12]) -> [u32; 16] {
    let mut state = [0u32; 16];
    state[..4].copy_from_slice(&SIGMA);
    for (word, bytes) in state[4..12].iter_mut().zip(key.chunks_exact(4)) {
        *word = u32::from_le_bytes(bytes.try_into().unwrap());
    }
    for (word, bytes) in state[13..].iter_mut().zip(nonce.chunks_exact(4)) {
        *word = u32::from_le_bytes(bytes.try_into().unwrap());
    }
    state
}

#[inline(always)]
fn quarter_round(x: &mut [u32; 16], a: usize, b: usize, c: usize, d: usize) {
    x[a] = x[a].wrapping_add(x[b]);
    x[d] = (x[d] ^ x[a]).rotate_left(16);
    x[c] = x[c].wrapping_add(x[d]);
    x[b] = (x[b] ^ x[c]).rotate_left(12);
    x[a] = x[a].wrapping_add(x[b]);
    x[d] = (x[d] ^ x[a]).rotate_left(8);
    x[c] = x[c].wrapping_add(x[d]);
    x[b] = (x[b] ^ x[c]).rotate_left(7);
}

/// One keystream block (RFC 8439, section 2.3.1) for the given counter.
fn block(state: &[u32; 16], counter: u32) -> [u8; BLOCK_LEN] {
    let mut input = *state;
    input[12] = counter;
    let mut x = input;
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
    let mut out = [0u8; BLOCK_LEN];
    for ((bytes, w), i) in out.chunks_exact_mut(4).zip(x).zip(input) {
        bytes.copy_from_slice(&w.wrapping_add(i).to_le_bytes());
    }
    out
}

type Row = [u32; LANES];

#[inline(always)]
fn add(a: &mut Row, b: &Row) {
    for (x, y) in a.iter_mut().zip(b) {
        *x = x.wrapping_add(*y);
    }
}

#[inline(always)]
fn xor_rotate(a: &mut Row, b: &Row, n: u32) {
    for (x, y) in a.iter_mut().zip(b) {
        *x = (*x ^ *y).rotate_left(n);
    }
}

#[inline(always)]
fn quarter_round_wide(x: &mut [Row; 16], a: usize, b: usize, c: usize, d: usize) {
    let (mut ra, mut rb, mut rc, mut rd) = (x[a], x[b], x[c], x[d]);
    add(&mut ra, &rb);
    xor_rotate(&mut rd, &ra, 16);
    add(&mut rc, &rd);
    xor_rotate(&mut rb, &rc, 12);
    add(&mut ra, &rb);
    xor_rotate(&mut rd, &ra, 8);
    add(&mut rc, &rd);
    xor_rotate(&mut rb, &rc, 7);
    (x[a], x[b], x[c], x[d]) = (ra, rb, rc, rd);
}

/// XOR `LANES` consecutive keystream blocks, starting at `counter`, into `chunk`.
#[inline(always)]
fn xor_wide(state: &[u32; 16], counter: u32, chunk: &mut [u8; WIDE_LEN]) {
    let mut input: [Row; 16] = std::array::from_fn(|i| [state[i]; LANES]);
    input[12] = std::array::from_fn(|lane| counter.wrapping_add(lane as u32));
    let mut x = input;
    for _ in 0..10 {
        quarter_round_wide(&mut x, 0, 4, 8, 12);
        quarter_round_wide(&mut x, 1, 5, 9, 13);
        quarter_round_wide(&mut x, 2, 6, 10, 14);
        quarter_round_wide(&mut x, 3, 7, 11, 15);
        quarter_round_wide(&mut x, 0, 5, 10, 15);
        quarter_round_wide(&mut x, 1, 6, 11, 12);
        quarter_round_wide(&mut x, 2, 7, 8, 13);
        quarter_round_wide(&mut x, 3, 4, 9, 14);
    }
    for (row, init) in x.iter_mut().zip(&input) {
        add(row, init);
    }
    for (lane, block) in chunk.chunks_exact_mut(BLOCK_LEN).enumerate() {
        for (bytes, row) in block.chunks_exact_mut(4).zip(&x) {
            let word = u32::from_le_bytes((&*bytes).try_into().unwrap()) ^ row[lane];
            bytes.copy_from_slice(&word.to_le_bytes());
        }
    }
}

/// Encrypt (or decrypt) data in place with ChaCha20 (RFC 8439, section 2.4): the keystream blocks for
/// counter, counter + 1, ... XORed into the data. The 32-bit block counter wraps around.
fn xor_stream(key: &[u8; 32], counter: u32, nonce: &[u8; 12], data: &mut [u8]) {
    let state = initial_state(key, nonce);
    let mut counter = counter;

    let mut wide = data.chunks_exact_mut(WIDE_LEN);
    for chunk in &mut wide {
        xor_wide(&state, counter, chunk.try_into().unwrap());
        counter = counter.wrapping_add(LANES as u32);
    }
    for chunk in wide.into_remainder().chunks_mut(BLOCK_LEN) {
        let keystream = block(&state, counter);
        for (byte, k) in chunk.iter_mut().zip(keystream) {
            *byte ^= k;
        }
        counter = counter.wrapping_add(1);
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
