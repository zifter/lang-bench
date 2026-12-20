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

// Each base is packed into 2 bits so that a k-mer (k <= 32) fits in a uint64 key.
// The code order A < C < G < T matches the byte order, so comparing codes of equal
// length is the same as comparing the k-mer strings.
const bases = "ACGT"

var baseCode = func() (t [256]uint8) {
	for i := 0; i < len(bases); i++ {
		t[bases[i]] = uint8(i)
	}
	return t
}()

// maxK is the longest k-mer that fits in a uint64 key.
const maxK = 32

func encode(s string) uint64 {
	var code uint64
	for i := 0; i < len(s); i++ {
		code = code<<2 | uint64(baseCode[s[i]])
	}
	return code
}

func decode(code uint64, k int) string {
	b := make([]byte, k)
	for i := k - 1; i >= 0; i-- {
		b[i] = bases[code&3]
		code >>= 2
	}
	return string(b)
}

// countKmers counts every k-mer of dna in a hash map keyed by its 2-bit encoding.
func countKmers(dna string, k int) map[uint64]int {
	if k < 1 || k > maxK {
		panic(fmt.Sprintf("k-mer length %d out of range [1, %d]", k, maxK))
	}
	n := len(dna) - k + 1
	if n <= 0 {
		return map[uint64]int{}
	}
	// There are at most 4^k distinct k-mers, and never more than there are positions.
	hint := n
	if k < 16 && 1<<(2*k) < hint {
		hint = 1 << (2 * k)
	}
	counts := make(map[uint64]int, hint)

	mask := uint64(1)<<(2*k) - 1 // k == 32 wraps to all ones, as intended
	code := encode(dna[:k-1])
	for i := k - 1; i < len(dna); i++ {
		code = (code<<2 | uint64(baseCode[dna[i]])) & mask
		counts[code]++
	}
	return counts
}

// mergeSort sorts s by less in O(n log n). (The file's imports are fixed, so the sort
// and slices packages are not available here.)
func mergeSort[T any](s []T, less func(a, b T) bool) {
	if len(s) < 2 {
		return
	}
	buf := make([]T, len(s))
	src, dst := s, buf
	for width := 1; width < len(s); width *= 2 {
		for lo := 0; lo < len(s); lo += 2 * width {
			mid := min(lo+width, len(s))
			hi := min(lo+2*width, len(s))
			i, j, o := lo, mid, lo
			for i < mid && j < hi {
				if less(src[j], src[i]) {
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
	if &src[0] != &s[0] {
		copy(s, src)
	}
}

// frequencies returns all k-mers of dna with their counts, most frequent first, then alphabetically.
// Use a hash map.
func frequencies(dna string, k int) []kmerCount {
	type entry struct {
		code  uint64
		count int
	}
	counts := countKmers(dna, k)
	entries := make([]entry, 0, len(counts))
	for code, c := range counts {
		entries = append(entries, entry{code, c})
	}
	mergeSort(entries, func(a, b entry) bool {
		if a.count != b.count {
			return a.count > b.count
		}
		return a.code < b.code
	})

	result := make([]kmerCount, len(entries))
	for i, e := range entries {
		result[i] = kmerCount{kmer: decode(e.code, k), count: e.count}
	}
	return result
}

// occurrences counts how many times probe occurs in dna (overlaps count) by counting all k-mers of its
// length in a hash map.
func occurrences(dna, probe string) int {
	if len(probe) == 0 || len(probe) > len(dna) {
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
