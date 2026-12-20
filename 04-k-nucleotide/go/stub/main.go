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

// frequencies returns all k-mers of dna with their counts, most frequent first, then alphabetically.
// Use a hash map.
func frequencies(dna string, k int) []kmerCount {
	// TODO: implement
	return nil
}

// occurrences counts how many times probe occurs in dna (overlaps count) by counting all k-mers of its
// length in a hash map.
func occurrences(dna, probe string) int {
	// TODO: implement
	return 0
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
