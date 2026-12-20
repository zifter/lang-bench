//! Base64 decoding (RFC 4648, standard alphabet, no padding, no whitespace), with iterators over 4-byte chunks.
use std::io::Write;
use std::time::Instant;

// BEGIN ALGORITHM
/// Marker bit for bytes outside the alphabet. A decoded quad only uses the low 24 bits,
/// so bit 31 is free to carry the error flag through the OR-combination.
const INVALID: u32 = 1 << 31;

/// Maps a Base64 alphabet byte to its 6-bit value, or `None` if it is not in the alphabet.
const fn sextet(byte: u8) -> Option<u32> {
    match byte {
        b'A'..=b'Z' => Some((byte - b'A') as u32),
        b'a'..=b'z' => Some((byte - b'a') as u32 + 26),
        b'0'..=b'9' => Some((byte - b'0') as u32 + 52),
        b'+' => Some(62),
        b'/' => Some(63),
        _ => None,
    }
}

/// Builds a lookup table giving each byte's sextet pre-shifted to its position in the 24-bit
/// group (`shift` = 18, 12, 6 or 0), or `INVALID` for bytes outside the alphabet.
const fn shifted_table(shift: u32) -> [u32; 256] {
    let mut table = [INVALID; 256];
    let mut i = 0;
    while i < 256 {
        if let Some(v) = sextet(i as u8) {
            table[i] = v << shift;
        }
        i += 1;
    }
    table
}

static TABLES: [[u32; 256]; 4] = [
    shifted_table(18),
    shifted_table(12),
    shifted_table(6),
    shifted_table(0),
];

/// Decode Base64 (standard alphabet, no padding, no whitespace).
/// Returns the decoded bytes, or None if the text is not valid in this format.
fn decode(text: &[u8]) -> Option<Vec<u8>> {
    if text.len() % 4 != 0 {
        return None;
    }
    let [t0, t1, t2, t3] = &TABLES;
    let mut out = vec![0u8; text.len() / 4 * 3];
    // Errors are accumulated branch-free and checked once at the end; valid input is the
    // common case, and invalid input is still fully rejected.
    let mut errors = 0u32;
    for (quad, dst) in text.chunks_exact(4).zip(out.chunks_exact_mut(3)) {
        let &[a, b, c, d] = quad else { unreachable!() };
        let group = t0[a as usize] | t1[b as usize] | t2[c as usize] | t3[d as usize];
        errors |= group;
        let [_, x, y, z] = group.to_be_bytes();
        dst.copy_from_slice(&[x, y, z]);
    }
    (errors & INVALID == 0).then_some(out)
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
