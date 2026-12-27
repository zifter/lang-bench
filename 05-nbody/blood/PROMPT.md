# N-body simulation in Blood

Simulate the four Jovian planets around the Sun (the Benchmarks Game task).

Input: a text file with one integer n, the number of steps (0 <= n). Use the Benchmarks Game initial
conditions (positions in AU, velocities in AU/day times 365.24, masses in solar masses times 4*pi^2),
offset the Sun's momentum, then print the total energy with 9 decimals, advance n steps of dt = 0.01, and
print the energy again. Output: two lines, "%.9f". The judge compares numerically with tolerance 1e-8,
since rounding differs between compilers.

## Your job

`solution/main.blood` is a complete program except for the part marked TODO between `BEGIN ALGORITHM` and
`END ALGORITHM`. It already reads the input file, times the algorithm, prints the result and reports the time.
Implement the marked functions there. You may add helper functions and types inside that region. Do not change
the code outside it, `check.sh` or `tests/`.

- Write the code the way an experienced Blood developer would write it for production: safe, idiomatic Blood with the standard library that ships with it.
- Single-threaded. No third-party libraries. No hand-written SIMD intrinsics or assembly.
- Implement the algorithm itself: do not call a library function that does the whole job.
- The program will be benchmarked after you finish, so performance matters, but correctness comes first.

## Blood

Blood is a new compiled language. Read `docs/SKILL.md` first, then `docs/guide/language.md` and
`docs/guide/ownership.md`; `docs/` has the rest of the guide, the reference and examples.

- The compiler checks types and ownership. Integer overflow, indexing and contracts (`requires`, `ensures`) are
  checked while the program runs: a failed check stops the program.
- The Blood checkout, with the standard library's sources, is readable at `$LANG_BENCH_BLOOD/src`.

## Checking

Run `./check.sh`. It builds the program with the Blood compiler (`blood build --release --opt 3`) and runs the public tests in `tests/`.
You are done when it prints `all tests pass`. The program is then checked again on hidden tests,
including large and random inputs, so make it correct for every valid input, not only for the public tests.
