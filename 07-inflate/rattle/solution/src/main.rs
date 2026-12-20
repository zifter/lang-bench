#![targets("x86_64-linux")]
//! Inflate: decompress a raw DEFLATE stream (RFC 1951).
mod algorithm;

use std::io::Write;
use std::time::Instant;

fn main() {
    let path = std::env::args().nth(1).expect("usage: main INPUT");
    let stream = std::fs::read(path).unwrap();

    let start = Instant::now();
    let out = algorithm::inflate(&stream);
    let elapsed = start.elapsed();

    let mut stdout = std::io::stdout().lock();
    match out {
        Some(bytes) => stdout.write_all(&bytes).unwrap(),
        None => stdout.write_all(b"invalid input\n").unwrap(),
    }
    eprintln!("time_ns={}", elapsed.as_nanos());
}
