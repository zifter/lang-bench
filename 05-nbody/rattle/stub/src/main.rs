#![targets("x86_64-linux")]
//! N-body: simulate the Jovian planets around the Sun with a symplectic integrator.
mod algorithm;

use std::time::Instant;

fn main() {
    let path = std::env::args().nth(1).expect("usage: main INPUT");
    let steps: u64 = std::fs::read_to_string(path).unwrap().trim().parse().unwrap();

    let start = Instant::now();
    let (before, after) = algorithm::simulate(steps);
    let elapsed = start.elapsed();

    println!("{before:.9}\n{after:.9}");
    eprintln!("time_ns={}", elapsed.as_nanos());
}
