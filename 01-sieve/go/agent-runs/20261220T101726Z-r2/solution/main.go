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
// The sieve works on odd numbers only: index i stands for the number 2i+1.
// The range is processed in cache-sized segments. Multiples of the smallest
// odd primes are not struck one by one; instead each segment is initialised
// from a precomputed periodic pattern.

const (
	segmentSize = 1 << 15 // bytes (odd numbers) per segment; fits in L1 cache
	// patternPeriod is 3*5*7*11*13: the pattern of odd multiples of these
	// primes repeats every patternPeriod indices.
	patternPeriod = 3 * 5 * 7 * 11 * 13
)

// patternPrimes are pre-sieved via the periodic pattern.
var patternPrimes = [...]int{3, 5, 7, 11, 13}

// isqrt returns floor(sqrt(n)) for n >= 0.
func isqrt(n int) int {
	if n < 2 {
		return n
	}
	x := n
	y := (x + 1) / 2
	for y < x {
		x = y
		y = (x + n/x) / 2
	}
	return x
}

// basePrimes returns the odd primes p with 13 < p <= limit, i.e. the primes
// that must be struck explicitly in each segment.
func basePrimes(limit int) []int {
	if limit < 17 {
		return nil
	}
	composite := make([]bool, limit+1)
	var primes []int
	for p := 3; p <= limit; p += 2 {
		if composite[p] {
			continue
		}
		if p > patternPrimes[len(patternPrimes)-1] {
			primes = append(primes, p)
		}
		for m := p * p; m <= limit; m += 2 * p {
			composite[m] = true
		}
	}
	return primes
}

// buildPattern returns a slice of length patternPeriod+segmentSize where
// entry i is 1 if 2i+1 is divisible by one of patternPrimes. Its extra tail
// lets any segment be filled with a single copy starting at lo%patternPeriod.
func buildPattern() []byte {
	pattern := make([]byte, patternPeriod+segmentSize)
	for _, p := range patternPrimes {
		// 2i+1 ≡ 0 (mod p)  <=>  i ≡ (p-1)/2 (mod p)
		for i := (p - 1) / 2; i < len(pattern); i += p {
			pattern[i] = 1
		}
	}
	return pattern
}

// sieve counts the primes p <= n and finds the largest one.
func sieve(n int) (count, largest int) {
	if n < 2 {
		return 0, 0
	}
	count, largest = 1, 2 // the prime 2

	total := (n + 1) / 2 // number of odd numbers in [1, n]
	primes := basePrimes(isqrt(n))
	// next[k] is the index of the next odd multiple of primes[k] to strike,
	// starting at primes[k]^2.
	next := make([]int, len(primes))
	for k, p := range primes {
		next[k] = (p*p - 1) / 2
	}

	pattern := buildPattern()
	segment := make([]byte, segmentSize)
	active := 0 // primes[:active] have p^2 within the sieved range so far

	for lo := 0; lo < total; lo += segmentSize {
		hi := lo + segmentSize
		if hi > total {
			hi = total
		}
		seg := segment[:hi-lo]

		off := lo % patternPeriod
		copy(seg, pattern[off:off+len(seg)])

		if lo == 0 {
			seg[0] = 1 // 1 is not prime
			// The pattern marks the pattern primes themselves; unmark them.
			for _, p := range patternPrimes {
				if i := (p - 1) / 2; i < len(seg) {
					seg[i] = 0
				}
			}
		}

		for active < len(primes) && next[active] < hi {
			active++
		}
		for k, p := range primes[:active] {
			j := next[k] - lo
			for ; j < len(seg); j += p {
				seg[j] = 1
			}
			next[k] = j + lo
		}

		marked := 0
		for _, b := range seg {
			marked += int(b)
		}
		if c := len(seg) - marked; c > 0 {
			count += c
			for i := len(seg) - 1; i >= 0; i-- {
				if seg[i] == 0 {
					largest = 2*(lo+i) + 1
					break
				}
			}
		}
	}
	return count, largest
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
