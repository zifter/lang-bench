# Base64 decoding in Rattle

Decode Base64 (RFC 4648 section 4, standard alphabet A-Z a-z 0-9 + /).

Input: a file of Base64 text. The format is restricted: no padding (the length is a multiple of 4),
no line breaks, no whitespace. Output: the decoded bytes, exactly. If the input is not valid in this
restricted format (length not a multiple of 4, or any byte outside the alphabet), the output is the
line "invalid input\n" instead.

## Your job

`solution/src/main.rs` is a complete program except for the part marked TODO between `BEGIN ALGORITHM` and
`END ALGORITHM`. It already reads the input file, times the algorithm, prints the result and reports the time.
Implement the marked functions there. You may add helper functions and types inside that region. Do not change
the code outside it, `check.sh` or `tests/`.

- Write the code the way an experienced Rattle developer would write it for production: Rattle with the standard library that ships with it.
- Single-threaded. No third-party libraries. No hand-written SIMD intrinsics or assembly.
- Implement the algorithm itself: do not call a library function that does the whole job.
- The program will be benchmarked after you finish, so performance matters, but correctness comes first.

## Rattle

Rattle is a Rust-like language whose functions carry contracts (`requires`, `ensures`) that the compiler
proves. Read `docs/GUIDE.md` first, then `docs/SKILL.md` for practical advice; `docs/` has the reference
and examples. The build fails unless every proof checks.

- Write the algorithm in plain Rattle (not the Rust dialect), so that the compiler proves memory safety and
  the absence of overflow and out-of-bounds indexing: no runtime bounds checks.
- Give the main algorithm function a contract: `#[total]` or `#[never_panics]` where it holds, and the
  `requires`/`ensures` clauses the proofs need. Do not weaken the contracts that `solution/` already has,
  and do not add `proved = False`, `--unproved` or axioms.

## Checking

Run `./check.sh`. It builds the program with the Rattle compiler with proofs checked (`rattle_binary` with `o3 = True`) and runs the public tests in `tests/`.
You are done when it prints `all tests pass`. The program is then checked again on hidden tests,
including large and random inputs, so make it correct for every valid input, not only for the public tests.
