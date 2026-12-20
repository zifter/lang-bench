"""k-nucleotide: count the k-mers of a DNA string with a hash map."""
import sys
import time

# BEGIN ALGORITHM
PROBES = ("GGT", "GGTA", "GGTATT", "GGTATTTTAATT", "GGTATTTTAATTTATAGT")


from collections import Counter


def _count_kmers(dna: str, k: int) -> Counter[str]:
    """Hash map from every k-mer of dna (overlapping) to its number of occurrences."""
    if k == 1:
        return Counter(dna)
    # Build the windows with map() so the whole loop runs in C: dna[i:i + k] for every start i.
    windows = map(slice, range(len(dna) - k + 1), range(k, len(dna) + 1))
    return Counter(map(dna.__getitem__, windows))


def frequencies(dna: str, k: int) -> list[tuple[str, int]]:
    """All k-mers of dna with their counts, most frequent first, then alphabetically. Use a hash map."""
    return sorted(_count_kmers(dna, k).items(), key=lambda item: (-item[1], item[0]))


def occurrences(dna: str, probe: str) -> int:
    """How many times probe occurs in dna (overlaps count): count all k-mers of its length in a hash map."""
    return _count_kmers(dna, len(probe))[probe]
# END ALGORITHM


def main() -> None:
    with open(sys.argv[1]) as f:
        dna = f.read()

    start = time.perf_counter_ns()
    blocks = [frequencies(dna, 1), frequencies(dna, 2)]
    found = [occurrences(dna, p) for p in PROBES]
    elapsed = time.perf_counter_ns() - start

    out = []
    for k, block in enumerate(blocks, 1):
        out += [f"{kmer} {100 * n / (len(dna) - k + 1):.3f}" for kmer, n in block]
        out.append("")
    out += [f"{n}\t{p}" for n, p in zip(found, PROBES)]
    print("\n".join(out))
    print(f"time_ns={elapsed}", file=sys.stderr)


main()
