#![targets("x86_64-linux")]
//! Inflate with Anthropic's verified decoder from Rattle's repository (examples/zlib/inflate), raw DEFLATE.
use std::io::Write;
use std::time::Instant;

// BEGIN ALGORITHM
/// The decompressed bytes, or None if the stream is malformed. Their decoder writes into a caller's buffer;
/// like their own benchmark driver, this one offers 64 MiB, allocated inside the timed call.
fn inflate(stream: &[u8]) -> Option<Vec<u8>> {
    let mut out = vec![0u8; 64 << 20];
    match inflate::inflate(stream, &mut out) {
        Ok((written, _read)) => {
            out.truncate(written);
            Some(out)
        }
        Err(_) => None,
    }
}
// END ALGORITHM

fn main() {
    let path = std::env::args().nth(1).expect("usage: main INPUT");
    let stream = std::fs::read(path).unwrap();

    let start = Instant::now();
    let out = inflate(&stream);
    let elapsed = start.elapsed();

    let mut stdout = std::io::stdout().lock();
    match out {
        Some(bytes) => stdout.write_all(&bytes).unwrap(),
        None => stdout.write_all(b"invalid input\n").unwrap(),
    }
    eprintln!("time_ns={}", elapsed.as_nanos());
}
