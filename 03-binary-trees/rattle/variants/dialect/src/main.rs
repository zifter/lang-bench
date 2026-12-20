//! Binary trees: allocate, walk and free many perfect binary trees (an allocator stress test).
use std::time::Instant;

// BEGIN ALGORITHM
struct Node {
    children: Option<(Box<Node>, Box<Node>)>,
}

fn make(depth: u32) -> Box<Node> {
    let children = (depth > 0).then(|| (make(depth - 1), make(depth - 1)));
    Box::new(Node { children })
}

fn check(node: &Node) -> u64 {
    1 + node.children.as_ref().map_or(0, |(l, r)| check(l) + check(r))
}

struct Report {
    stretch_check: u64,
    rounds: Vec<(u64, u32, u64)>, // (iterations, depth, summed check)
    long_lived_check: u64,
}

fn run(max_depth: u32, min_depth: u32) -> Report {
    let stretch_check = check(&make(max_depth + 1)); // dropped at the end of the statement
    let long_lived = make(max_depth);
    let rounds = (min_depth..=max_depth)
        .step_by(2)
        .map(|depth| {
            let iterations = 1u64 << (max_depth - depth + min_depth);
            let sum = (0..iterations).map(|_| check(&make(depth))).sum();
            (iterations, depth, sum)
        })
        .collect();
    Report { stretch_check, rounds, long_lived_check: check(&long_lived) }
}
// END ALGORITHM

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
