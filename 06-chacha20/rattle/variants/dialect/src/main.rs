//! ChaCha20 (RFC 8439): encrypt a message. A benchmark, not production crypto: use a vetted library for that.
use std::io::Write;
use std::time::Instant;

// BEGIN ALGORITHM
fn quarter_round(s: &mut [u32; 16], a: usize, b: usize, c: usize, d: usize) {
    s[a] = s[a].wrapping_add(s[b]);
    s[d] = (s[d] ^ s[a]).rotate_left(16);
    s[c] = s[c].wrapping_add(s[d]);
    s[b] = (s[b] ^ s[c]).rotate_left(12);
    s[a] = s[a].wrapping_add(s[b]);
    s[d] = (s[d] ^ s[a]).rotate_left(8);
    s[c] = s[c].wrapping_add(s[d]);
    s[b] = (s[b] ^ s[c]).rotate_left(7);
}

/// The 64-byte keystream block for one counter value (RFC 8439, section 2.3).
fn block(key: &[u8; 32], counter: u32, nonce: &[u8; 12]) -> [u8; 64] {
    let word = |bytes: &[u8]| u32::from_le_bytes(bytes.try_into().unwrap());
    let mut init = [0u32; 16];
    init[..4].copy_from_slice(&[0x61707865, 0x3320646e, 0x79622d32, 0x6b206574]);
    for (dst, src) in init[4..12].iter_mut().zip(key.chunks_exact(4)) {
        *dst = word(src);
    }
    init[12] = counter;
    for (dst, src) in init[13..].iter_mut().zip(nonce.chunks_exact(4)) {
        *dst = word(src);
    }
    let mut s = init;
    for _ in 0..10 {
        quarter_round(&mut s, 0, 4, 8, 12);
        quarter_round(&mut s, 1, 5, 9, 13);
        quarter_round(&mut s, 2, 6, 10, 14);
        quarter_round(&mut s, 3, 7, 11, 15);
        quarter_round(&mut s, 0, 5, 10, 15);
        quarter_round(&mut s, 1, 6, 11, 12);
        quarter_round(&mut s, 2, 7, 8, 13);
        quarter_round(&mut s, 3, 4, 9, 14);
    }
    let mut out = [0u8; 64];
    for ((dst, x), y) in out.chunks_exact_mut(4).zip(s).zip(init) {
        dst.copy_from_slice(&x.wrapping_add(y).to_le_bytes());
    }
    out
}

/// Encrypts (or decrypts) data in place (RFC 8439, section 2.4).
fn xor_stream(key: &[u8; 32], counter: u32, nonce: &[u8; 12], data: &mut [u8]) {
    for (i, chunk) in data.chunks_mut(64).enumerate() {
        let keystream = block(key, counter.wrapping_add(i as u32), nonce);
        for (byte, k) in chunk.iter_mut().zip(keystream) {
            *byte ^= k;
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
