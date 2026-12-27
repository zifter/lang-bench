# ChaCha20 in Blood

Encrypt with the ChaCha20 stream cipher (RFC 8439, section 2.4). A benchmark, not production crypto.

Input: a binary file: a 32-byte key, a 12-byte nonce, a 4-byte initial block counter (little-endian), then
the plaintext (any length, possibly empty). Output: the ciphertext, exactly as many bytes as the plaintext.
Fixtures include the RFC 8439 test vectors (sections 2.4.2 and A.2).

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
