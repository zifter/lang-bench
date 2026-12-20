//! ChaCha20 (RFC 8439): encrypt a message. A benchmark, not production crypto: use a vetted library for that.
use std::io::Write;
use std::time::Instant;

// BEGIN ALGORITHM
/// Encrypt (or decrypt) data in place with ChaCha20 (RFC 8439, section 2.4): the keystream blocks for
/// counter, counter + 1, ... XORed into the data.
fn xor_stream(key: &[u8; 32], counter: u32, nonce: &[u8; 12], data: &mut [u8]) {
    todo!("implement")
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
