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

// run builds, walks and frees the trees as described in PROMPT.md and returns the numbers to print.
func run(maxDepth, minDepth int) (stretch int, rounds []round, longLived int) {
	// TODO: implement
	return 0, nil, 0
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
