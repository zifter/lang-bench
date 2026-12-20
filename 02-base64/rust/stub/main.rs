//! Base64 decoding (RFC 4648, standard alphabet, no padding, no whitespace), with iterators over 4-byte chunks.
use std::io::Write;
use std::time::Instant;

// BEGIN ALGORITHM
/// Decode Base64 (standard alphabet, no padding, no whitespace).
/// Returns the decoded bytes, or None if the text is not valid in this format.
fn decode(text: &[u8]) -> Option<Vec<u8>> {
    todo!("implement")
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
