//! Base64 decoding (RFC 4648, standard alphabet, no padding, no whitespace), with iterators over 4-byte chunks.
use std::io::Write;
use std::time::Instant;

// BEGIN ALGORITHM
/// Marker in `DECODE_TABLE` for bytes outside the alphabet. Every valid sextet is < 64,
/// so the high bit of an OR over looked-up values tells whether any input byte was invalid.
const INVALID: u8 = 0xFF;

/// Maps each input byte to its 6-bit value, or `INVALID`.
const DECODE_TABLE: [u8; 256] = {
    const ALPHABET: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut table = [INVALID; 256];
    let mut i = 0;
    while i < ALPHABET.len() {
        table[ALPHABET[i] as usize] = i as u8;
        i += 1;
    }
    table
};

/// Decode Base64 (standard alphabet, no padding, no whitespace).
/// Returns the decoded bytes, or None if the text is not valid in this format.
fn decode(text: &[u8]) -> Option<Vec<u8>> {
    if text.len() % 4 != 0 {
        return None;
    }
    let mut out = vec![0u8; text.len() / 4 * 3];
    // Validity is accumulated branch-free and checked once at the end: invalid input is
    // the rare case, so keeping the hot loop free of data-dependent branches pays off.
    let mut bad = 0u8;
    for (quad, triple) in text.chunks_exact(4).zip(out.chunks_exact_mut(3)) {
        let [a, b, c, d] = [quad[0], quad[1], quad[2], quad[3]].map(|x| DECODE_TABLE[usize::from(x)]);
        bad |= a | b | c | d;
        let n = (u32::from(a) << 18) | (u32::from(b) << 12) | (u32::from(c) << 6) | u32::from(d);
        let [_, x, y, z] = n.to_be_bytes();
        triple.copy_from_slice(&[x, y, z]);
    }
    (bad & 0x80 == 0).then_some(out)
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
