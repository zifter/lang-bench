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
// A set bit means "composite". The range is processed in segments that fit in
// L1 cache, and each segment is initialised from a precomputed pattern that
// already has the multiples of the smallest odd primes crossed off.

const (
	segmentWords = 4096 // 32 KiB per segment
	segmentBits  = segmentWords * 64
	// presieveProduct is 3*5*7*11*13. A pattern of that many words is periodic
	// both in 64-bit words and in the multiples of each of those primes.
	presieveProduct = 3 * 5 * 7 * 11 * 13
)

var presievePrimes = [...]int{3, 5, 7, 11, 13}

// buildPresievePattern returns presieveProduct words in which every odd multiple
// of the presieve primes (including the primes themselves) is marked.
func buildPresievePattern() []uint64 {
	pattern := make([]uint64, presieveProduct)
	nbits := uint(presieveProduct * 64)
	for _, p := range presievePrimes {
		step := uint(p)
		for j := uint(p-1) / 2; j < nbits; j += step {
			pattern[j>>6] |= 1 << (j & 63)
		}
	}
	return pattern
}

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

// basePrimes returns the odd primes in (13, limit] using a simple sieve.
func basePrimes(limit int) []int {
	if limit < 17 {
		return nil
	}
	composite := make([]bool, limit+1)
	var primes []int
	for i := 3; i <= limit; i += 2 {
		if composite[i] {
			continue
		}
		if i > 13 {
			primes = append(primes, i)
		}
		for j := i * i; j <= limit; j += 2 * i {
			composite[j] = true
		}
	}
	return primes
}

// popcount returns the number of set bits in x.
func popcount(x uint64) int {
	x -= (x >> 1) & 0x5555555555555555
	x = (x & 0x3333333333333333) + ((x >> 2) & 0x3333333333333333)
	x = (x + (x >> 4)) & 0x0f0f0f0f0f0f0f0f
	return int((x * 0x0101010101010101) >> 56)
}

// highestBit returns the index of the most significant set bit of x != 0.
func highestBit(x uint64) int {
	b := 0
	for s := 32; s > 0; s >>= 1 {
		if x>>uint(s) != 0 {
			x >>= uint(s)
			b += s
		}
	}
	return b
}

// sieve counts the primes p <= n and finds the largest one.
func sieve(n int) (count, largest int) {
	if n < 2 {
		return 0, 0
	}
	// The prime 2 is handled here; the sieve covers odd numbers only.
	count, largest = 1, 2

	half := (n + 1) / 2 // number of odd values in [1, n]: indices 0..half-1
	primes := basePrimes(isqrt(n))
	next := make([]int, len(primes)) // next index to cross off, per prime
	for k, p := range primes {
		next[k] = (p*p - 1) / 2
	}

	pattern := buildPresievePattern()
	seg := make([]uint64, segmentWords)

	for lo := 0; lo < half; lo += segmentBits {
		nbits := half - lo
		if nbits > segmentBits {
			nbits = segmentBits
		}
		nwords := (nbits + 63) / 64
		words := seg[:nwords]

		// Initialise from the presieve pattern; lo is a multiple of 64.
		off := (lo / 64) % presieveProduct
		for filled := 0; filled < nwords; {
			filled += copy(words[filled:], pattern[off:])
			off = 0
		}
		if lo == 0 {
			// 1 is not prime; the presieve primes themselves are.
			words[0] |= 1
			for _, p := range presievePrimes {
				words[0] &^= 1 << uint((p-1)/2)
			}
		}

		// Cross off odd multiples of the remaining base primes.
		limit := uint(nbits)
		for k, p := range primes {
			step := uint(p)
			j := uint(next[k] - lo)
			for ; j < limit; j += step {
				words[j>>6] |= 1 << (j & 63)
			}
			next[k] = int(j) + lo
		}

		// Mark bits past the end of the range as composite.
		if r := nbits % 64; r != 0 {
			words[nwords-1] |= ^uint64(0) << uint(r)
		}

		composites := 0
		for _, w := range words {
			composites += popcount(w)
		}
		segPrimes := nwords*64 - composites
		if segPrimes == 0 {
			continue
		}
		count += segPrimes
		for w := nwords - 1; w >= 0; w-- {
			if words[w] != ^uint64(0) {
				idx := lo + w*64 + highestBit(^words[w])
				largest = 2*idx + 1
				break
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
