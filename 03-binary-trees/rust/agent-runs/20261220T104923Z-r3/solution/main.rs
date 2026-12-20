//! Binary trees: allocate, walk and free many perfect binary trees (an allocator stress test).
use std::time::Instant;

// BEGIN ALGORITHM
use std::num::NonZeroU32;

struct Report {
    stretch_check: u64,
    rounds: Vec<(u64, u32, u64)>, // (iterations, depth, summed check)
    long_lived_check: u64,
}

/// Build, walk and free the trees as described in PROMPT.md and return the numbers to print.
fn run(max_depth: u32, min_depth: u32) -> Report {
    // The stretch tree gets its own arena, released before the long-lived tree is built.
    let stretch_check = Arena::with_depth(max_depth + 1).build(max_depth + 1).check();

    let mut long_lived_arena = Arena::with_depth(max_depth);
    let long_lived = long_lived_arena.build(max_depth);

    // One pool reused by every short-lived tree: each `build` frees the previous tree.
    let mut arena = Arena::with_depth(max_depth);
    let rounds = (min_depth..=max_depth)
        .step_by(2)
        .map(|depth| {
            let iterations = 1u64 << (max_depth - depth + min_depth);
            let sum = (0..iterations).map(|_| arena.build(depth).check()).sum();
            (iterations, depth, sum)
        })
        .collect();

    Report { stretch_check, rounds, long_lived_check: long_lived.check() }
}

/// A tree node in an [`Arena`]: the indices of its two children, or `None` for a leaf.
///
/// Nodes are stored in pre-order, so a child never sits at index 0 (the root's slot); that
/// lets `NonZeroU32` provide the niche that keeps a node at 8 bytes.
#[derive(Clone, Copy)]
struct Node {
    children: Option<(NonZeroU32, NonZeroU32)>,
}

/// A memory pool holding one tree at a time. Building a new tree frees the previous one
/// (clearing the node vector) but keeps the allocation, so repeated builds don't hit malloc.
struct Arena {
    nodes: Vec<Node>,
}

/// A tree stored in an [`Arena`]; its root is at index 0.
struct Tree<'a> {
    nodes: &'a [Node],
}

impl Arena {
    /// An arena with room for a tree of the given depth without reallocating.
    fn with_depth(depth: u32) -> Self {
        Arena { nodes: Vec::with_capacity(node_count(depth)) }
    }

    /// Frees the current tree and builds a perfect tree of `depth` in its place.
    fn build(&mut self, depth: u32) -> Tree<'_> {
        assert!(node_count(depth) <= u32::MAX as usize, "tree of depth {depth} is too large");
        self.nodes.clear();
        self.nodes.reserve(node_count(depth));
        self.build_node(depth);
        Tree { nodes: &self.nodes }
    }

    /// Appends a subtree of `depth` in pre-order and returns the index of its root.
    fn build_node(&mut self, depth: u32) -> usize {
        let index = self.nodes.len();
        self.nodes.push(Node { children: None });
        if depth > 0 {
            let left = self.build_node(depth - 1);
            let right = self.build_node(depth - 1);
            self.nodes[index].children = Some((child_index(left), child_index(right)));
        }
        index
    }
}

/// Converts the position of a non-root node into a child link.
fn child_index(index: usize) -> NonZeroU32 {
    // `build` checked that every index fits in u32; children follow their parent, so are > 0.
    NonZeroU32::new(index as u32).expect("a child is never at the root's index")
}

impl Tree<'_> {
    /// Counts the nodes by walking the tree from its root.
    fn check(&self) -> u64 {
        self.check_node(0)
    }

    fn check_node(&self, index: usize) -> u64 {
        match self.nodes[index].children {
            None => 1,
            Some((left, right)) => {
                1 + self.check_node(left.get() as usize) + self.check_node(right.get() as usize)
            }
        }
    }
}

/// Number of nodes in a perfect binary tree of `depth` (used to size the arena).
fn node_count(depth: u32) -> usize {
    (1usize << (depth + 1)) - 1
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
