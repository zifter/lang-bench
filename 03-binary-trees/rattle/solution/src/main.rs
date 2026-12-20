#![targets("x86_64-linux")]
//! Binary trees: allocate, walk and free many perfect binary trees (an allocator stress test).
mod algorithm;

use algorithm::run;
use std::time::Instant;

fn main() {
    let path = std::env::args().nth(1).expect("usage: main INPUT");
    let n: u32 = std::fs::read_to_string(path).unwrap().trim().parse().unwrap();
    let (min_depth, max_depth) = (4, n.max(6));

    let start = Instant::now();
    let r = run(max_depth, min_depth);
    let elapsed = start.elapsed();

    println!("stretch tree of depth {}\t check: {}", max_depth + 1, r.stretch_check);
    for (iterations, depth, sum) in r.rounds {
        println!("{iterations}\t trees of depth {depth}\t check: {sum}");
    }
    println!("long lived tree of depth {max_depth}\t check: {}", r.long_lived_check);
    eprintln!("time_ns={}", elapsed.as_nanos());
}
