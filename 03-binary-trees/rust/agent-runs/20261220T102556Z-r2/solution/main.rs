//! Binary trees: allocate, walk and free many perfect binary trees (an allocator stress test).
use std::time::Instant;

// BEGIN ALGORITHM
struct Report {
    stretch_check: u64,
    rounds: Vec<(u64, u32, u64)>, // (iterations, depth, summed check)
    long_lived_check: u64,
}

/// Index of a node inside its tree's arena.
type NodeId = u32;

/// Sentinel child index marking a leaf.
const NIL: NodeId = NodeId::MAX;

/// A tree node: either a leaf (`left == NIL`) or an inner node with two children.
#[derive(Clone, Copy)]
struct Node {
    left: NodeId,
    right: NodeId,
}

/// A binary tree whose nodes live in one contiguous arena (a memory pool).
///
/// Every node is a separate arena slot linked by index, so building and walking the tree
/// touches every node, while allocation is a cheap bump and freeing releases the whole pool
/// at once. Clearing keeps the capacity so one pool can be reused for many short-lived trees.
struct Tree {
    nodes: Vec<Node>,
    root: NodeId,
}

impl Tree {
    /// An empty tree with room for a perfect tree of `depth` without reallocating.
    fn with_capacity_for_depth(depth: u32) -> Self {
        Tree { nodes: Vec::with_capacity(node_count(depth)), root: NIL }
    }

    /// Build a perfect tree of `depth`.
    fn new(depth: u32) -> Self {
        let mut tree = Self::with_capacity_for_depth(depth);
        tree.rebuild(depth);
        tree
    }

    /// Free the current nodes (keeping the pool's memory) and build a fresh perfect tree of `depth`.
    fn rebuild(&mut self, depth: u32) {
        assert!(node_count(depth) < NIL as usize, "tree of depth {depth} does not fit u32 node ids");
        self.nodes.clear();
        self.root = self.build(depth);
    }

    fn build(&mut self, depth: u32) -> NodeId {
        let id = self.nodes.len() as NodeId;
        self.nodes.push(Node { left: NIL, right: NIL });
        if depth > 0 {
            let left = self.build(depth - 1);
            let right = self.build(depth - 1);
            self.nodes[id as usize] = Node { left, right };
        }
        id
    }

    /// Count the nodes by walking the tree from the root.
    fn check(&self) -> u64 {
        if self.root == NIL { 0 } else { self.check_from(self.root) }
    }

    fn check_from(&self, id: NodeId) -> u64 {
        let node = self.nodes[id as usize];
        if node.left == NIL {
            1
        } else {
            1 + self.check_from(node.left) + self.check_from(node.right)
        }
    }
}

/// Number of nodes in a perfect tree of `depth`.
fn node_count(depth: u32) -> usize {
    (1usize << (depth + 1)) - 1
}

/// Build, walk and free the trees as described in PROMPT.md and return the numbers to print.
fn run(max_depth: u32, min_depth: u32) -> Report {
    let stretch_check = Tree::new(max_depth + 1).check();

    let long_lived = Tree::new(max_depth);

    let mut pool = Tree::with_capacity_for_depth(max_depth);
    let rounds = (min_depth..=max_depth)
        .step_by(2)
        .map(|depth| {
            let iterations = 1u64 << (max_depth - depth + min_depth);
            let mut sum = 0;
            for _ in 0..iterations {
                pool.rebuild(depth);
                sum += pool.check();
            }
            (iterations, depth, sum)
        })
        .collect();

    Report { stretch_check, rounds, long_lived_check: long_lived.check() }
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
