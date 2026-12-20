//! Base64 decoding (RFC 4648, standard alphabet, no padding, no whitespace), with iterators over 4-byte chunks.
use std::io::Write;
use std::time::Instant;

// BEGIN ALGORITHM
/// Decode Base64 (standard alphabet, no padding, no whitespace).
/// Returns the decoded bytes, or None if the text is not valid in this format.
fn decode(text: &[u8]) -> Option<Vec<u8>> {
    if text.len() % 4 != 0 {
        return None;
    }
    let mut out = vec![0u8; text.len() / 4 * 3];

    // Process in blocks of 8 quads (32 input bytes -> 24 output bytes), deferring the validity
    // check to the end of each block so the hot loop stays branch-free and vectorizable.
    const QUADS: usize = 8;
    let mut in_blocks = text.chunks_exact(4 * QUADS);
    let mut out_blocks = out.chunks_exact_mut(3 * QUADS);
    for (src, dst) in in_blocks.by_ref().zip(out_blocks.by_ref()) {
        let mut bad = 0u8;
        for (quad, tri) in src.chunks_exact(4).zip(dst.chunks_exact_mut(3)) {
            bad |= decode_quad(quad.try_into().unwrap(), tri.try_into().unwrap());
        }
        if bad & INVALID != 0 {
            return None;
        }
    }

    let mut bad = 0u8;
    for (quad, tri) in in_blocks
        .remainder()
        .chunks_exact(4)
        .zip(out_blocks.into_remainder().chunks_exact_mut(3))
    {
        bad |= decode_quad(quad.try_into().unwrap(), tri.try_into().unwrap());
    }
    if bad & INVALID != 0 {
        return None;
    }
    Some(out)
}

/// Marker for bytes outside the alphabet; every valid sextet is below 64, so this bit is never set by one.
const INVALID: u8 = 0x80;

/// Maps an input byte to its 6-bit value, or `INVALID`.
const DECODE_TABLE: [u8; 256] = {
    let alphabet = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut table = [INVALID; 256];
    let mut i = 0;
    while i < alphabet.len() {
        table[alphabet[i] as usize] = i as u8;
        i += 1;
    }
    table
};

/// Decodes one 4-character group into 3 bytes. Returns the OR of the looked-up values, which has
/// the `INVALID` bit set iff any character was outside the alphabet (the output is then garbage).
#[inline(always)]
fn decode_quad(quad: &[u8; 4], tri: &mut [u8; 3]) -> u8 {
    let [a, b, c, d] = quad.map(|byte| DECODE_TABLE[byte as usize]);
    let word = (u32::from(a) << 18) | (u32::from(b) << 12) | (u32::from(c) << 6) | u32::from(d);
    let [_, x, y, z] = word.to_be_bytes();
    *tri = [x, y, z];
    a | b | c | d
}
// END ALGORITHM

fn main() {
    let path = std::env::args().nth(1).expect("usage: main INPUT");
    let text = std::fs::read(path).unwrap();

    let start = Instant::now();
    let out = decode(&text);
    let elapsed = start.elapsed();

    let mut stdout = std::io::stdout().lock();
    match out {
        Some(bytes) => stdout.write_all(&bytes).unwrap(),
        None => stdout.write_all(b"invalid input\n").unwrap(),
    }
    eprintln!("time_ns={}", elapsed.as_nanos());
}
