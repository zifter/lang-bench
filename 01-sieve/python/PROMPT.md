# Sieve of Eratosthenes in Python

Count the primes up to N and print the largest one.

Input: a text file with one integer N (2 <= N <= 10^9) and a newline.
Output: "<count> <largest>\n" — the number of primes p <= N and the largest such p.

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
