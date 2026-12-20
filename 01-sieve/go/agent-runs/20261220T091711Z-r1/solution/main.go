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
// The sieve works on odd numbers only: bit i of the sieve stands for 2i+1.
// A set bit means "composite" (or "not a candidate"). The range is processed
// in cache-sized segments so the working set stays in L1.
const (
	segWords = 1 << 12 // 32 KiB of words per segment
	segBits  = segWords * 64
)

// presieveGroups are small primes whose multiples are removed by stamping a
// precomputed periodic bit pattern over each segment instead of sieving them
// one multiple at a time. Primes are grouped so each pattern stays small.
var presieveGroups = [][]int{{3, 5, 7}, {11, 13}, {17, 19}, {23, 29}, {31, 37}}

// firstSievingPrime is the smallest prime not covered by presieveGroups.
const firstSievingPrime = 41

// sieve counts the primes p <= n and finds the largest one.
func sieve(n int) (count, largest int) {
	if n < 2 {
		return 0, 0
	}
	count, largest = 1, 2 // the prime 2
	if n < 3 {
		return count, largest
	}

	total := (n-1)/2 + 1 // bits 0..total-1 represent the odd numbers 1..n

	// Primes used for segment sieving, with the index of the next odd
	// multiple to cross off (relative to the current segment).
	var primes, next []int
	for _, p := range smallPrimes(isqrt(n)) {
		if p >= firstSievingPrime {
			primes = append(primes, p)
			next = append(next, (p*p-1)/2)
		}
	}

	patterns := make([][]uint64, len(presieveGroups))
	for g, group := range presieveGroups {
		patterns[g] = buildPattern(group)
	}

	seg := new([segWords]uint64)
	for lo := 0; lo < total; lo += segBits {
		bits := total - lo
		if bits > segBits {
			bits = segBits
		}
		nw := (bits + 63) / 64
		words := seg[:nw]

		presieve(words, lo/64, patterns)
		if lo == 0 {
			words[0] |= 1 // 1 is not prime
			// The patterns crossed off the presieve primes themselves.
			for _, group := range presieveGroups {
				for _, p := range group {
					if i := (p - 1) / 2; i < bits {
						words[i>>6] &^= 1 << (uint(i) & 63)
					}
				}
			}
		}

		for k, p := range primes {
			j := next[k]
			for ; j < bits; j += p {
				words[j>>6] |= 1 << (uint(j) & 63)
			}
			next[k] = j - bits
		}

		// Bits past n in the final word are not candidates.
		if tail := bits & 63; tail != 0 {
			words[nw-1] |= ^uint64(0) << uint(tail)
		}

		c := 0
		for _, w := range words {
			c += popcount(^w)
		}
		if c > 0 {
			count += c
			largest = 2*(lo+highestZero(words)) + 1
		}
	}
	return count, largest
}

// buildPattern returns the bit pattern, in odd-index space, marking every odd
// multiple of the given primes. Its length in words is the product of the
// primes, since 64*product is a multiple of each prime.
func buildPattern(group []int) []uint64 {
	period := 1
	for _, p := range group {
		period *= p
	}
	pat := make([]uint64, period)
	for _, p := range group {
		// 2i+1 is an odd multiple of p exactly when i ≡ (p-1)/2 (mod p).
		for i := (p - 1) / 2; i < period*64; i += p {
			pat[i>>6] |= 1 << (uint(i) & 63)
		}
	}
	return pat
}

// presieve initialises words, whose first word has global index firstWord,
// with the union of all presieve patterns.
func presieve(words []uint64, firstWord int, patterns [][]uint64) {
	for g, pat := range patterns {
		period := len(pat)
		off := firstWord % period
		if g == 0 {
			for i := range words {
				words[i] = pat[off]
				if off++; off == period {
					off = 0
				}
			}
			continue
		}
		for i := range words {
			words[i] |= pat[off]
			if off++; off == period {
				off = 0
			}
		}
	}
}

// smallPrimes returns all primes <= limit using a plain sieve.
func smallPrimes(limit int) []int {
	if limit < 2 {
		return nil
	}
	composite := make([]bool, limit+1)
	primes := []int{2}
	for p := 3; p <= limit; p += 2 {
		if composite[p] {
			continue
		}
		primes = append(primes, p)
		for m := p * p; m <= limit; m += 2 * p {
			composite[m] = true
		}
	}
	return primes
}

// isqrt returns the largest r with r*r <= n, for n >= 0.
func isqrt(n int) int {
	if n < 2 {
		return n
	}
	// Newton's method from an overestimate converges monotonically downward.
	r := n
	for {
		s := (r + n/r) / 2
		if s >= r {
			return r
		}
		r = s
	}
}

// popcount returns the number of set bits in x.
func popcount(x uint64) int {
	const (
		m1  = 0x5555555555555555
		m2  = 0x3333333333333333
		m4  = 0x0f0f0f0f0f0f0f0f
		h01 = 0x0101010101010101
	)
	x -= (x >> 1) & m1
	x = (x & m2) + ((x >> 2) & m2)
	x = (x + (x >> 4)) & m4
	return int((x * h01) >> 56)
}

// highestZero returns the index of the highest clear bit in words.
// The caller guarantees at least one clear bit exists.
func highestZero(words []uint64) int {
	for i := len(words) - 1; i >= 0; i-- {
		if z := ^words[i]; z != 0 {
			b := 63
			for z>>uint(b) == 0 {
				b--
			}
			return i*64 + b
		}
	}
	return -1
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
