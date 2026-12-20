# k-nucleotide in Python

Count the k-mers of a DNA string with a hash map (after the Benchmarks Game task).

Input: a file of bases, each one of the bytes A, C, G, T, with no newline.
Output:
1. For k = 1 and then k = 2: every k-mer that occurs, sorted by count descending and then by the k-mer
   ascending, one per line as "<kmer> <percent>" where percent = 100 * count / (len - k + 1), printed with
   3 decimals. A blank line after each block.
2. For each of GGT, GGTA, GGTATT, GGTATTTTAATT, GGTATTTTAATTTATAGT: count every occurrence (overlapping ones
   too) by counting all k-mers of that length in a hash map, and print "<count>\t<kmer>".
For an input shorter than k, the block is empty and the count is 0.

## Your job

`solution/main.py` is a complete program except for the part marked TODO between `BEGIN ALGORITHM` and
`END ALGORITHM`. It already reads the input file, times the algorithm, prints the result and reports the time.
Implement the marked functions there. You may add helper functions and types inside that region. Do not change
the code outside it, `check.sh` or `tests/`.

- Write the code the way an experienced Python developer would write it for production: idiomatic Python 3 with the standard library.
- Single-threaded. No third-party libraries. No hand-written SIMD intrinsics or assembly.
- Implement the algorithm itself: do not call a library function that does the whole job.
- The program will be benchmarked after you finish, so performance matters, but correctness comes first.

## Checking

Run `./check.sh`. It builds the program with CPython 3.15, no third-party packages and runs the public tests in `tests/`.
You are done when it prints `all tests pass`. The program is then checked again on hidden tests,
including large and random inputs, so make it correct for every valid input, not only for the public tests.
