//! ChaCha20 (RFC 8439): encrypt a message. A benchmark, not production crypto: use a vetted library for that.
use std::io::Write;
use std::time::Instant;

// BEGIN ALGORITHM
/// Encrypt (or decrypt) data in place with ChaCha20 (RFC 8439, section 2.4): the keystream blocks for
/// counter, counter + 1, ... XORed into the data.
fn xor_stream(key: &[u8; 32], counter: u32, nonce: &[u8; 12], data: &mut [u8]) {
    let mut state = [0u32; 16];
    state[..4].copy_from_slice(&[0x6170_7865, 0x3320_646e, 0x7962_2d32, 0x6b20_6574]);
    for (word, bytes) in state[4..12].iter_mut().zip(key.chunks_exact(4)) {
        *word = u32::from_le_bytes(bytes.try_into().unwrap());
    }
    for (word, bytes) in state[13..16].iter_mut().zip(nonce.chunks_exact(4)) {
        *word = u32::from_le_bytes(bytes.try_into().unwrap());
    }

    let mut keystream = [0u8; BATCH_BYTES];
    let mut block_counter = counter;
    for chunk in data.chunks_mut(BATCH_BYTES) {
        state[12] = block_counter;
        keystream_batch(&state, &mut keystream);
        for (d, k) in chunk.iter_mut().zip(&keystream) {
            *d ^= k;
        }
        // The block counter is a 32-bit field; it wraps like the u32 it is.
        block_counter = block_counter.wrapping_add(LANES as u32);
    }
}

/// Number of blocks computed together. Each state word is held as `[u32; LANES]`, so the
/// round arithmetic is lane-wise and the compiler maps it onto vector registers (8 x 32 = 256 bits).
const LANES: usize = 8;
const BATCH_BYTES: usize = 64 * LANES;

type Lanes = [u32; LANES];

#[inline(always)]
fn add(a: Lanes, b: Lanes) -> Lanes {
    std::array::from_fn(|l| a[l].wrapping_add(b[l]))
}

#[inline(always)]
fn xor_rotl(a: Lanes, b: Lanes, n: u32) -> Lanes {
    std::array::from_fn(|l| (a[l] ^ b[l]).rotate_left(n))
}

#[inline(always)]
fn quarter_round(x: &mut [Lanes; 16], a: usize, b: usize, c: usize, d: usize) {
    let (mut va, mut vb, mut vc, mut vd) = (x[a], x[b], x[c], x[d]);
    va = add(va, vb);
    vd = xor_rotl(vd, va, 16);
    vc = add(vc, vd);
    vb = xor_rotl(vb, vc, 12);
    va = add(va, vb);
    vd = xor_rotl(vd, va, 8);
    vc = add(vc, vd);
    vb = xor_rotl(vb, vc, 7);
    (x[a], x[b], x[c], x[d]) = (va, vb, vc, vd);
}

/// Writes the keystream blocks for counters `state[12]`, `state[12] + 1`, ... (`LANES` blocks,
/// wrapping modulo 2^32) into `out`, one 64-byte block after another.
#[inline(always)]
fn keystream_batch(state: &[u32; 16], out: &mut [u8; BATCH_BYTES]) {
    let init: [Lanes; 16] = std::array::from_fn(|i| {
        if i == 12 {
            std::array::from_fn(|l| state[12].wrapping_add(l as u32))
        } else {
            [state[i]; LANES]
        }
    });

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

    for (block, out_block) in out.chunks_exact_mut(64).enumerate() {
        for (i, word) in out_block.chunks_exact_mut(4).enumerate() {
            word.copy_from_slice(&x[i][block].wrapping_add(init[i][block]).to_le_bytes());
        }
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
