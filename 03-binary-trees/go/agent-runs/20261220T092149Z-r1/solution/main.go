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

// node is a binary tree node. Leaves have both children nil.
type node struct{ left, right *node }

// count walks the tree and returns the number of nodes in it.
func (n *node) count() int {
	if n.left == nil {
		return 1
	}
	return 1 + n.left.count() + n.right.count()
}

// arena is a bump allocator for nodes. Resetting it frees every tree built
// from it at once, so the trees in the hot loop cost no GC work.
type arena struct {
	nodes []node
	next  int
}

// newArena returns an arena large enough to hold one perfect tree of the given depth.
func newArena(depth int) *arena {
	return &arena{nodes: make([]node, 1<<(depth+1)-1)}
}

// reset frees all nodes allocated from the arena.
func (a *arena) reset() { a.next = 0 }

// build allocates a perfect binary tree of the given depth from the arena.
func (a *arena) build(depth int) *node {
	n := &a.nodes[a.next]
	a.next++
	if depth == 0 {
		n.left, n.right = nil, nil
		return n
	}
	n.left = a.build(depth - 1)
	n.right = a.build(depth - 1)
	return n
}

// run builds, walks and frees the trees as described in PROMPT.md and returns the numbers to print.
func run(maxDepth, minDepth int) (stretch int, rounds []round, longLived int) {
	// The working arena is sized for the stretch tree and reused for every short-lived tree.
	work := newArena(maxDepth + 1)
	stretch = work.build(maxDepth + 1).count()
	work.reset()

	long := newArena(maxDepth)
	longTree := long.build(maxDepth)

	for depth := minDepth; depth <= maxDepth; depth += 2 {
		iterations := 1 << (maxDepth - depth + minDepth)
		sum := 0
		for i := 0; i < iterations; i++ {
			sum += work.build(depth).count()
			work.reset()
		}
		rounds = append(rounds, round{iterations, depth, sum})
	}

	return stretch, rounds, longTree.count()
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
