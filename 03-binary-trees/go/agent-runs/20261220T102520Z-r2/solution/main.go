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

// node is a tree node stored in an arena. Children are arena indices; leaves use -1.
// Using int32 indices instead of pointers keeps nodes small and invisible to the GC scanner.
type node struct{ left, right int32 }

// arena is a bump allocator for tree nodes. Resetting it frees every tree allocated in it at once.
type arena struct{ nodes []node }

// newArena returns an arena able to hold a perfect tree of the given depth without growing.
func newArena(depth int) *arena {
	return &arena{nodes: make([]node, 0, treeSize(depth))}
}

// treeSize is the node count of a perfect tree of the given depth, used only for preallocation.
func treeSize(depth int) int { return 1<<(depth+1) - 1 }

// reset frees all nodes in the arena while keeping its memory for reuse.
func (a *arena) reset() { a.nodes = a.nodes[:0] }

// build allocates a perfect tree of the given depth and returns the index of its root.
func (a *arena) build(depth int) int32 {
	i := int32(len(a.nodes))
	a.nodes = append(a.nodes, node{-1, -1})
	if depth > 0 {
		l := a.build(depth - 1)
		r := a.build(depth - 1)
		a.nodes[i] = node{l, r}
	}
	return i
}

// check walks the tree rooted at i and returns its node count.
func (a *arena) check(i int32) int {
	n := a.nodes[i]
	if n.left < 0 {
		return 1
	}
	return 1 + a.check(n.left) + a.check(n.right)
}

// run builds, walks and frees the trees as described in PROMPT.md and returns the numbers to print.
func run(maxDepth, minDepth int) (stretch int, rounds []round, longLived int) {
	// Stretch tree: build, count, free. Its arena is then reused for the long-lived tree.
	big := newArena(maxDepth + 1)
	stretch = big.check(big.build(maxDepth + 1))
	big.reset()

	longRoot := big.build(maxDepth)

	// Short-lived trees share one arena that is reset after each tree.
	work := newArena(maxDepth)
	for depth := minDepth; depth <= maxDepth; depth += 2 {
		iterations := 1 << (maxDepth - depth + minDepth)
		sum := 0
		for i := 0; i < iterations; i++ {
			sum += work.check(work.build(depth))
			work.reset()
		}
		rounds = append(rounds, round{iterations, depth, sum})
	}

	longLived = big.check(longRoot)
	return stretch, rounds, longLived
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
