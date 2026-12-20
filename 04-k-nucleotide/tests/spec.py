r"""Count the k-mers of a DNA string with a hash map (after the Benchmarks Game task).

Input: a file of bases, each one of the bytes A, C, G, T, with no newline.
Output:
1. For k = 1 and then k = 2: every k-mer that occurs, sorted by count descending and then by the k-mer
   ascending, one per line as "<kmer> <percent>" where percent = 100 * count / (len - k + 1), printed with
   3 decimals. A blank line after each block.
2. For each of GGT, GGTA, GGTATT, GGTATTTTAATT, GGTATTTTAATTTATAGT: count every occurrence (overlapping ones
   too) by counting all k-mers of that length in a hash map, and print "<count>\t<kmer>".
For an input shorter than k, the block is empty and the count is 0."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
from fixtures import dna  # noqa: E402

SIZES = {"S": 100_000, "M": 1_000_000, "L": 10_000_000}
PROBES = ("GGT", "GGTA", "GGTATT", "GGTATTTTAATT", "GGTATTTTAATTTATAGT")


def bench_input(size):
    return dna(3, size)


def public_cases():
    return {"empty": b"", "one": b"G", "tiny": b"GGTATTTTAATTTATAGTGGT", "probe-overlap": b"GGTGGTGGTA",
            "random-1k": dna(4, 1000), "random-50k": dna(5, 50_000)}


def hidden_cases(seed):
    return {"random-a": dna(seed, 123_457), "random-b": dna(seed + 1, 7)}


def reference(inp: bytes) -> bytes:
    s = inp.decode("ascii")
    out = []
    for k in (1, 2):
        counts = {}
        for i in range(len(s) - k + 1):  # a plain dict loop: independent of the Counter-based solution
            counts[s[i:i + k]] = counts.get(s[i:i + k], 0) + 1
        total = len(s) - k + 1
        for kmer, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
            out.append(f"{kmer} {100 * n / total:.3f}")
        out.append("")
    for p in PROBES:
        n, start = 0, s.find(p)
        while start >= 0:
            n, start = n + 1, s.find(p, start + 1)
        out.append(f"{n}\t{p}")
    return ("\n".join(out) + "\n").encode()
