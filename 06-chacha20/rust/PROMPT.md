# ChaCha20 in Rust

Encrypt with the ChaCha20 stream cipher (RFC 8439, section 2.4). A benchmark, not production crypto.

Input: a binary file: a 32-byte key, a 12-byte nonce, a 4-byte initial block counter (little-endian), then
the plaintext (any length, possibly empty). Output: the ciphertext, exactly as many bytes as the plaintext.
Fixtures include the RFC 8439 test vectors (sections 2.4.2 and A.2).

## Your job

`solution/main.rs` is a complete program except for the part marked TODO between `BEGIN ALGORITHM` and
`END ALGORITHM`. It already reads the input file, times the algorithm, prints the result and reports the time.
Implement the marked functions there. You may add helper functions and types inside that region. Do not change
the code outside it, `check.sh` or `tests/`.

- Write the code the way an experienced Rust developer would write it for production: safe, idiomatic Rust (edition 2024) with the standard library, and `unsafe` only where you would defend it in a code review.
- Single-threaded. No third-party libraries. No hand-written SIMD intrinsics or assembly.
- Implement the algorithm itself: do not call a library function that does the whole job.
- The program will be benchmarked after you finish, so performance matters, but correctness comes first.

## Checking

Run `./check.sh`. It builds the program with rustc --edition 2024 -C opt-level=3 (no Cargo, no crates) and runs the public tests in `tests/`.
You are done when it prints `all tests pass`. The program is then checked again on hidden tests,
including large and random inputs, so make it correct for every valid input, not only for the public tests.
