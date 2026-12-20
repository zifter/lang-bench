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
func sieve(n int) (count, largest int) {
	composite := make([]bool, n+1)
	for p := 2; p*p <= n; p++ {
		if composite[p] {
			continue
		}
		for m := p * p; m <= n; m += p {
			composite[m] = true
		}
	}
	for i := 2; i <= n; i++ {
		if !composite[i] {
			count++
			largest = i
		}
	}
	return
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
