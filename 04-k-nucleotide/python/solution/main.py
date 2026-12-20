"""k-nucleotide: count the k-mers of a DNA string with a hash map."""
import sys
import time
from collections import Counter

# BEGIN ALGORITHM
PROBES = ("GGT", "GGTA", "GGTATT", "GGTATTTTAATT", "GGTATTTTAATTTATAGT")


def count(dna: str, k: int) -> Counter:
    return Counter(dna[i : i + k] for i in range(len(dna) - k + 1))


def frequencies(dna: str, k: int) -> list[tuple[str, int]]:
    """k-mers sorted by count, most frequent first, then alphabetically."""
    return sorted(count(dna, k).items(), key=lambda kv: (-kv[1], kv[0]))


def occurrences(dna: str, probe: str) -> int:
    return count(dna, len(probe))[probe]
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
