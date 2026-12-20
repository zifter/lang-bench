//! Binary trees: allocate, walk and free many perfect binary trees (an allocator stress test).
use std::time::Instant;

// BEGIN ALGORITHM
struct Report {
    stretch_check: u64,
    rounds: Vec<(u64, u32, u64)>, // (iterations, depth, summed check)
    long_lived_check: u64,
}

/// A tree node in an arena; children are referenced by index into the same arena.
/// Leaves store `NO_CHILD` in both slots.
#[derive(Clone, Copy)]
struct Node {
    left: u32,
    right: u32,
}

const NO_CHILD: u32 = u32::MAX;

/// A pool of nodes holding one tree at a time. Building a tree allocates every node in the pool;
/// `clear` frees them all at once while keeping the backing storage for the next tree, which is how
/// a pool allocator would serve this workload.
struct Arena {
    nodes: Vec<Node>,
}

impl Arena {
    fn with_depth(depth: u32) -> Self {
        Arena { nodes: Vec::with_capacity(node_count(depth)) }
    }

    /// Builds a perfect tree of the given depth and returns the index of its root.
    fn build(&mut self, depth: u32) -> u32 {
        let node = if depth == 0 {
            Node { left: NO_CHILD, right: NO_CHILD }
        } else {
            let left = self.build(depth - 1);
            let right = self.build(depth - 1);
            Node { left, right }
        };
        let index = u32::try_from(self.nodes.len()).expect("arena exceeds u32 indices");
        self.nodes.push(node);
        index
    }

    /// Walks the tree rooted at `root` and counts its nodes.
    fn check(&self, root: u32) -> u64 {
        let Node { left, right } = self.nodes[root as usize];
        if left == NO_CHILD {
            1
        } else {
            1 + self.check(left) + self.check(right)
        }
    }

    fn clear(&mut self) {
        self.nodes.clear();
    }
}

/// Number of nodes in a perfect tree of the given depth (used only to size the arena).
fn node_count(depth: u32) -> usize {
    (1usize << (depth + 1)) - 1
}

/// Build, walk and free the trees as described in PROMPT.md and return the numbers to print.
fn run(max_depth: u32, min_depth: u32) -> Report {
    let stretch_check = {
        let mut arena = Arena::with_depth(max_depth + 1);
        let root = arena.build(max_depth + 1);
        arena.check(root)
    };

    let mut long_lived = Arena::with_depth(max_depth);
    let long_lived_root = long_lived.build(max_depth);

    let mut arena = Arena::with_depth(max_depth);
    let rounds = (min_depth..=max_depth)
        .step_by(2)
        .map(|depth| {
            let iterations = 1u64 << (max_depth - depth + min_depth);
            let mut sum = 0;
            for _ in 0..iterations {
                let root = arena.build(depth);
                sum += arena.check(root);
                arena.clear();
            }
            (iterations, depth, sum)
        })
        .collect();

    Report { stretch_check, rounds, long_lived_check: long_lived.check(long_lived_root) }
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
