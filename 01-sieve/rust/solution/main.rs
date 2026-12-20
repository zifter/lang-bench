//! Sieve of Eratosthenes: count the primes up to N and find the largest one.
use std::time::Instant;

// BEGIN ALGORITHM
fn sieve(n: usize) -> (usize, usize) {
    let mut composite = vec![false; n + 1];
    let mut p = 2;
    while p * p <= n {
        if !composite[p] {
            for m in (p * p..=n).step_by(p) {
                composite[m] = true;
            }
        }
        p += 1;
    }
    (2..=n)
        .filter(|&i| !composite[i])
        .fold((0, 0), |(count, _), i| (count + 1, i))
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
