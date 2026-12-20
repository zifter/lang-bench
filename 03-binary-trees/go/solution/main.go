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
type Node struct {
	left, right *Node
}

func newTree(depth int) *Node {
	if depth == 0 {
		return &Node{}
	}
	return &Node{newTree(depth - 1), newTree(depth - 1)}
}

func (n *Node) check() int {
	if n.left == nil {
		return 1
	}
	return 1 + n.left.check() + n.right.check()
}

type round struct{ iterations, depth, sum int }

func run(maxDepth, minDepth int) (stretch int, rounds []round, longLived int) {
	stretch = newTree(maxDepth + 1).check() // garbage right after the walk
	tree := newTree(maxDepth)
	for depth := minDepth; depth <= maxDepth; depth += 2 {
		iterations := 1 << (maxDepth - depth + minDepth)
		sum := 0
		for i := 0; i < iterations; i++ {
			sum += newTree(depth).check()
		}
		rounds = append(rounds, round{iterations, depth, sum})
	}
	return stretch, rounds, tree.check()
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
