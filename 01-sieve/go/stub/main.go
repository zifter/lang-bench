// Sieve of Eratosthenes: count the primes up to N and find the largest one.
package main

import (
	"fmt"
	"os"
	"strconv"
	"strings"
	"time"
)

// BEGIN ALGORITHM
// sieve counts the primes p <= n and finds the largest one.
func sieve(n int) (count, largest int) {
	// TODO: implement
	return 0, 0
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

	start := time.Now()
	count, largest := sieve(n)
	elapsed := time.Since(start)

	fmt.Println(count, largest)
	fmt.Fprintf(os.Stderr, "time_ns=%d\n", elapsed.Nanoseconds())
}
