//! Sieve of Eratosthenes: count the primes up to N and find the largest one.
use std::time::Instant;

// BEGIN ALGORITHM
/// Count the primes p <= n and find the largest one. Returns (count, largest).
fn sieve(n: usize) -> (usize, usize) {
    todo!("implement")
}
// END ALGORITHM

fn main() {
    let path = std::env::args().nth(1).expect("usage: main INPUT");
    let n: usize = std::fs::read_to_string(path).unwrap().trim().parse().unwrap();

    let start = Instant::now();
    let (count, largest) = sieve(n);
    let elapsed = start.elapsed();

    println!("{count} {largest}");
    eprintln!("time_ns={}", elapsed.as_nanos());
}
