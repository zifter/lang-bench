#![targets("x86_64-linux")]
//! Sieve of Eratosthenes: count the primes up to N and find the largest one.
mod algorithm;

use std::time::Instant;

fn main() {
    let path = std::env::args().nth(1).expect("usage: main INPUT");
    let n: u32 = std::fs::read_to_string(path).unwrap().trim().parse().unwrap();

    let start = Instant::now();
    let (count, largest) = algorithm::sieve(n);
    let elapsed = start.elapsed();

    println!("{count} {largest}");
    eprintln!("time_ns={}", elapsed.as_nanos());
}
