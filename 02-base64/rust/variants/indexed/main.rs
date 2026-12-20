//! Base64 decoding with plain indices, like the C++ and Go versions. Indexing is bounds-checked
//! unless the optimizer can show the index is in range.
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
        let a = TABLE[text[i] as usize] as u32;
        let b = TABLE[text[i + 1] as usize] as u32;
        let c = TABLE[text[i + 2] as usize] as u32;
        let d = TABLE[text[i + 3] as usize] as u32;
        if (a | b | c | d) & 0xC0 != 0 {
            return None; // valid sextets are below 64
        }
        let word = a << 18 | b << 12 | c << 6 | d;
        out[o] = (word >> 16) as u8;
        out[o + 1] = (word >> 8) as u8;
        out[o + 2] = word as u8;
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
