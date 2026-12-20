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

// Each base is packed into 2 bits (A=0, C=1, G=2, T=3), so a k-mer with k <= 32 fits in a uint64 and
// numeric order of keys of equal length matches alphabetical order of the k-mers.
const bases = "ACGT"

var baseCode = func() (t [256]uint64) {
	for i := 0; i < len(bases); i++ {
		t[bases[i]] = uint64(i)
	}
	return t
}()

// encode packs s into its 2-bit representation.
func encode(s string) uint64 {
	var key uint64
	for i := 0; i < len(s); i++ {
		key = key<<2 | baseCode[s[i]]
	}
	return key
}

// decode unpacks a k-mer of length k from key.
func decode(key uint64, k int) string {
	b := make([]byte, k)
	for i := k - 1; i >= 0; i-- {
		b[i] = bases[key&3]
		key >>= 2
	}
	return string(b)
}

// countKmers counts every k-mer of dna (overlapping) in a map keyed by its 2-bit encoding.
func countKmers(dna string, k int) map[uint64]int {
	if k <= 0 || k > 32 || len(dna) < k {
		return map[uint64]int{}
	}
	sizeHint := len(dna) - k + 1
	if k < 16 && sizeHint > 1<<(2*k) {
		sizeHint = 1 << (2 * k)
	}
	if sizeHint > 1<<16 {
		sizeHint = 1 << 16 // let large tables grow on demand rather than over-allocate
	}
	counts := make(map[uint64]int, sizeHint)

	mask := ^uint64(0)
	if k < 32 {
		mask = 1<<(2*k) - 1
	}
	key := encode(dna[:k-1])
	for i := k - 1; i < len(dna); i++ {
		key = (key<<2 | baseCode[dna[i]]) & mask
		counts[key]++
	}
	return counts
}

// frequencies returns all k-mers of dna with their counts, most frequent first, then alphabetically.
// Use a hash map.
func frequencies(dna string, k int) []kmerCount {
	counts := countKmers(dna, k)
	type entry struct {
		key   uint64
		count int
	}
	entries := make([]entry, 0, len(counts))
	for key, c := range counts {
		entries = append(entries, entry{key, c})
	}
	// Insertion sort: the import list is fixed and the result holds at most 4^k entries (16 for k=2).
	less := func(a, b entry) bool {
		if a.count != b.count {
			return a.count > b.count
		}
		return a.key < b.key
	}
	for i := 1; i < len(entries); i++ {
		for j := i; j > 0 && less(entries[j], entries[j-1]); j-- {
			entries[j], entries[j-1] = entries[j-1], entries[j]
		}
	}
	result := make([]kmerCount, len(entries))
	for i, e := range entries {
		result[i] = kmerCount{kmer: decode(e.key, k), count: e.count}
	}
	return result
}

// occurrences counts how many times probe occurs in dna (overlaps count) by counting all k-mers of its
// length in a hash map.
func occurrences(dna, probe string) int {
	if len(probe) == 0 || len(dna) < len(probe) {
		return 0
	}
	return countKmers(dna, len(probe))[encode(probe)]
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
