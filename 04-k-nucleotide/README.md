# 04. k-nucleotide (medium)

Count the k-mers of a DNA string with a hash map (after the Benchmarks Game task).

Input: a file of bases, each one of the bytes A, C, G, T, with no newline.
Output:
1. For k = 1 and then k = 2: every k-mer that occurs, sorted by count descending and then by the k-mer
   ascending, one per line as "<kmer> <percent>" where percent = 100 * count / (len - k + 1), printed with
   3 decimals. A blank line after each block.
2. For each of GGT, GGTA, GGTATT, GGTATTTTAATT, GGTATTTTAATTTATAGT: count every occurrence (overlapping ones
   too) by counting all k-mers of that length in a hash map, and print "<count>\t<kmer>".
For an input shorter than k, the block is empty and the count is 0.

## Sizes

| label | size |
|---|---|
| S | 100,000 |
| M | 1,000,000 |
| L | 10,000,000 |

## Files

- `tests/spec.py` — input generator (fixed seeds), the independent reference implementation, hidden cases
- `tests/public/` — public test inputs and expected outputs; `tests/SHA256SUMS` — hashes of every fixture
- `<lang>/solution/` — the hand-written reference solution
- `<lang>/stub/` — what the agent starts from; `<lang>/PROMPT.md` — the exact task given to the agent
- `<lang>/check.sh` — build and run the public tests; `<lang>/agent-runs/` — what the agent wrote, with transcripts
- `<lang>/variants/` — extra hand-written versions where they show something (see the root README)

Check one: `04-k-nucleotide/cpp/check.sh` or `python3 tools/harness.py check k-nucleotide cpp --hidden 7`.
