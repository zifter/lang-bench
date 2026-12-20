// k-nucleotide: count the k-mers of a DNA string with a hash map.
package main

import (
	"fmt"
	"os"
	"time"
)

// BEGIN ALGORITHM
var probes = []string{"GGT", "GGTA", "GGTATT", "GGTATTTTAATT", "GGTATTTTAATTTATAGT"}

type kmerCount struct {
	kmer  string
	count int
}

// Each base is packed into 2 bits. The codes follow alphabetical order (A < C < G < T), so comparing
// packed keys of equal length compares the k-mers alphabetically.
const bases = "ACGT"

var baseCode = func() (t [256]uint8) {
	for i := 0; i < len(bases); i++ {
		t[bases[i]] = uint8(i)
	}
	return t
}()

// maxK is the longest k-mer that fits in a uint64 key at 2 bits per base.
const maxK = 32

// countKmers counts every k-mer of dna (1 <= k <= maxK) in a map keyed by its packed encoding.
func countKmers(dna string, k int) map[uint64]int {
	n := len(dna) - k + 1
	if k < 1 || k > maxK || n <= 0 {
		return map[uint64]int{}
	}
	hint := n
	if k < 16 && 1<<(2*k) < hint {
		hint = 1 << (2 * k)
	}
	counts := make(map[uint64]int, hint)

	mask := ^uint64(0)
	if k < maxK {
		mask = 1<<(2*k) - 1
	}
	var key uint64
	for i := 0; i < k-1; i++ {
		key = key<<2 | uint64(baseCode[dna[i]])
	}
	for i := k - 1; i < len(dna); i++ {
		key = (key<<2 | uint64(baseCode[dna[i]])) & mask
		counts[key]++
	}
	return counts
}

// encode packs a k-mer into its key; ok is false if it cannot occur in valid input.
func encode(kmer string) (key uint64, ok bool) {
	if len(kmer) == 0 || len(kmer) > maxK {
		return 0, false
	}
	for i := 0; i < len(kmer); i++ {
		c := kmer[i]
		if c != 'A' && c != 'C' && c != 'G' && c != 'T' {
			return 0, false
		}
		key = key<<2 | uint64(baseCode[c])
	}
	return key, true
}

// decode unpacks a key into its k-mer of length k.
func decode(key uint64, k int) string {
	b := make([]byte, k)
	for i := k - 1; i >= 0; i-- {
		b[i] = bases[key&3]
		key >>= 2
	}
	return string(b)
}

type entry struct {
	key   uint64
	count int
}

// before reports whether a sorts before b: higher count first, then alphabetically by k-mer.
func before(a, b entry) bool {
	if a.count != b.count {
		return a.count > b.count
	}
	return a.key < b.key
}

// sortEntries sorts entries with a bottom-up merge sort (O(n log n)); keys are unique, so stability
// does not matter.
func sortEntries(entries []entry) {
	n := len(entries)
	if n < 2 {
		return
	}
	src, dst := entries, make([]entry, n)
	for width := 1; width < n; width *= 2 {
		for lo := 0; lo < n; lo += 2 * width {
			mid, hi := lo+width, lo+2*width
			if mid > n {
				mid = n
			}
			if hi > n {
				hi = n
			}
			i, j, o := lo, mid, lo
			for i < mid && j < hi {
				if before(src[j], src[i]) {
					dst[o] = src[j]
					j++
				} else {
					dst[o] = src[i]
					i++
				}
				o++
			}
			o += copy(dst[o:], src[i:mid])
			copy(dst[o:], src[j:hi])
		}
		src, dst = dst, src
	}
	if &src[0] != &entries[0] {
		copy(entries, src)
	}
}

// frequencies returns all k-mers of dna with their counts, most frequent first, then alphabetically.
// Use a hash map.
func frequencies(dna string, k int) []kmerCount {
	counts := countKmers(dna, k)

	entries := make([]entry, 0, len(counts))
	for key, c := range counts {
		entries = append(entries, entry{key, c})
	}
	sortEntries(entries)

	result := make([]kmerCount, len(entries))
	for i, e := range entries {
		result[i] = kmerCount{kmer: decode(e.key, k), count: e.count}
	}
	return result
}

// occurrences counts how many times probe occurs in dna (overlaps count) by counting all k-mers of its
// length in a hash map.
func occurrences(dna, probe string) int {
	key, ok := encode(probe)
	if !ok {
		return 0
	}
	return countKmers(dna, len(probe))[key]
}

// END ALGORITHM

func main() {
	data, err := os.ReadFile(os.Args[1])
	if err != nil {
		panic(err)
	}
	dna := string(data)

	start := time.Now()
	blocks := [][]kmerCount{frequencies(dna, 1), frequencies(dna, 2)}
	found := make([]int, len(probes))
	for i, p := range probes {
		found[i] = occurrences(dna, p)
	}
	elapsed := time.Since(start)

	for i, block := range blocks {
		total := float64(len(dna) - i)
		for _, kc := range block {
			fmt.Printf("%s %.3f\n", kc.kmer, 100*float64(kc.count)/total)
		}
		fmt.Println()
	}
	for i, p := range probes {
		fmt.Printf("%d\t%s\n", found[i], p)
	}
	fmt.Fprintf(os.Stderr, "time_ns=%d\n", elapsed.Nanoseconds())
}
