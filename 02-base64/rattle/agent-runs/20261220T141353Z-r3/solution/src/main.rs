#![targets("x86_64-linux")]
//! Base64 decoding (RFC 4648, standard alphabet, no padding, no whitespace).
mod algorithm;

use std::io::Write;
use std::time::Instant;

fn main() {
    let path = std::env::args().nth(1).expect("usage: main INPUT");
    let text = std::fs::read(path).unwrap();

    let start = Instant::now();
    let out = algorithm::decode(&text);
    let elapsed = start.elapsed();

    let mut stdout = std::io::stdout().lock();
    match out {
        Some(bytes) => stdout.write_all(&bytes).unwrap(),
        None => stdout.write_all(b"invalid input\n").unwrap(),
    }
    eprintln!("time_ns={}", elapsed.as_nanos());
}
