// k-nucleotide: count the k-mers of a DNA string with a hash map.
package main

import (
	"fmt"
	"os"
	"sort"
	"time"
)

// BEGIN ALGORITHM
var probes = []string{"GGT", "GGTA", "GGTATT", "GGTATTTTAATT", "GGTATTTTAATTTATAGT"}

type kmerCount struct {
	kmer  string
	count int
}

func count(dna string, k int) map[string]int {
	counts := make(map[string]int)
	for i := 0; i+k <= len(dna); i++ {
		counts[dna[i:i+k]]++
	}
	return counts
}

// frequencies returns the k-mers sorted by count, most frequent first, then alphabetically.
func frequencies(dna string, k int) []kmerCount {
	counts := count(dna, k)
	sorted := make([]kmerCount, 0, len(counts))
	for kmer, n := range counts {
		sorted = append(sorted, kmerCount{kmer, n})
	}
	sort.Slice(sorted, func(i, j int) bool {
		if sorted[i].count != sorted[j].count {
			return sorted[i].count > sorted[j].count
		}
		return sorted[i].kmer < sorted[j].kmer
	})
	return sorted
}

func occurrences(dna, probe string) int {
	return count(dna, len(probe))[probe]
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
