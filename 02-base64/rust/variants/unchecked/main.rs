//! Base64 decoding with plain indices and no bounds checks: get_unchecked inside unsafe.
//! The SAFETY comments carry the argument that the indices are in range; the compiler does not check it.
use std::io::Write;
use std::time::Instant;

// BEGIN ALGORITHM
const ALPHABET: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
const INVALID: u8 = 0xFF;
const TABLE: [u8; 256] = {
    let mut table = [INVALID; 256];
    let mut i = 0;
    while i < ALPHABET.len() {
        table[ALPHABET[i] as usize] = i as u8;
        i += 1;
    }
    table
};

/// The decoded bytes, or None if the text is not valid Base64.
fn decode(text: &[u8]) -> Option<Vec<u8>> {
    if text.len() % 4 != 0 {
        return None;
    }
    let mut out = vec![0u8; text.len() / 4 * 3];
    let (mut i, mut o) = (0, 0);
    while i < text.len() {
        // SAFETY: len % 4 == 0, i % 4 == 0 and i < len, so i + 3 < len. Any u8 indexes the 256-entry table.
        let (a, b, c, d) = unsafe {
            (
                *TABLE.get_unchecked(*text.get_unchecked(i) as usize) as u32,
                *TABLE.get_unchecked(*text.get_unchecked(i + 1) as usize) as u32,
                *TABLE.get_unchecked(*text.get_unchecked(i + 2) as usize) as u32,
                *TABLE.get_unchecked(*text.get_unchecked(i + 3) as usize) as u32,
            )
        };
        if (a | b | c | d) & 0xC0 != 0 {
            return None; // valid sextets are below 64
        }
        let word = a << 18 | b << 12 | c << 6 | d;
        // SAFETY: o == i / 4 * 3 and out.len() == len / 4 * 3, so o + 2 < out.len().
        unsafe {
            *out.get_unchecked_mut(o) = (word >> 16) as u8;
            *out.get_unchecked_mut(o + 1) = (word >> 8) as u8;
            *out.get_unchecked_mut(o + 2) = word as u8;
        }
        i += 4;
        o += 3;
    }
    Some(out)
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
