// Binary trees: allocate, walk and free many perfect binary trees (an allocator and GC stress test).
package main

import (
	"fmt"
	"os"
	"strconv"
	"strings"
	"time"
)

// BEGIN ALGORITHM
type round struct{ iterations, depth, sum int }

// node is a binary tree node; leaves have both children nil.
type node struct{ left, right *node }

// newTree allocates a perfect binary tree of the given depth. All nodes of a tree are carved out of
// one slice so that a tree costs a single allocation; the tree is released as a unit once unreachable.
func newTree(depth int) *node {
	nodes := make([]node, 1<<(depth+1)-1)
	link(nodes)
	return &nodes[0]
}

// link wires nodes (whose length is 2^(d+1)-1) into a perfect tree in pre-order layout:
// nodes[0] is the root, followed by the left subtree and then the right subtree.
func link(nodes []node) {
	if len(nodes) == 1 {
		return
	}
	half := len(nodes) / 2 // size of each subtree
	left, right := nodes[1:1+half], nodes[1+half:]
	nodes[0].left, nodes[0].right = &left[0], &right[0]
	link(left)
	link(right)
}

// count walks the tree and returns its number of nodes.
func (n *node) count() int {
	if n.left == nil {
		return 1
	}
	return 1 + n.left.count() + n.right.count()
}

// run builds, walks and frees the trees as described in PROMPT.md and returns the numbers to print.
func run(maxDepth, minDepth int) (stretch int, rounds []round, longLived int) {
	stretch = newTree(maxDepth + 1).count()

	long := newTree(maxDepth)

	for depth := minDepth; depth <= maxDepth; depth += 2 {
		iterations := 1 << (maxDepth - depth + minDepth)
		sum := 0
		for i := 0; i < iterations; i++ {
			sum += newTree(depth).count()
		}
		rounds = append(rounds, round{iterations, depth, sum})
	}

	return stretch, rounds, long.count()
}

// END ALGORITHM

func main() {
	data, err := os.ReadFile(os.Args[1])
	if err != nil {
		panic(err)
	}
	n, err := strconv.Atoi(strings.TrimSpace(string(data)))
	if err != nil {
		panic(err)
	}
	minDepth, maxDepth := 4, max(6, n)

	start := time.Now()
	stretch, rounds, longLived := run(maxDepth, minDepth)
	elapsed := time.Since(start)

	fmt.Printf("stretch tree of depth %d\t check: %d\n", maxDepth+1, stretch)
	for _, r := range rounds {
		fmt.Printf("%d\t trees of depth %d\t check: %d\n", r.iterations, r.depth, r.sum)
	}
	fmt.Printf("long lived tree of depth %d\t check: %d\n", maxDepth, longLived)
	fmt.Fprintf(os.Stderr, "time_ns=%d\n", elapsed.Nanoseconds())
}
