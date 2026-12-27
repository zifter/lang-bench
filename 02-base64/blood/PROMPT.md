# Base64 decoding in Blood

Decode Base64 (RFC 4648 section 4, standard alphabet A-Z a-z 0-9 + /).

Input: a file of Base64 text. The format is restricted: no padding (the length is a multiple of 4),
no line breaks, no whitespace. Output: the decoded bytes, exactly. If the input is not valid in this
restricted format (length not a multiple of 4, or any byte outside the alphabet), the output is the
line "invalid input\n" instead.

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
