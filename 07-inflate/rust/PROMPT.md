# Inflate (DEFLATE decompression) in Rust

Decompress a raw DEFLATE stream (RFC 1951): stored, fixed-Huffman and dynamic-Huffman blocks.

Input: a file holding one raw DEFLATE stream (no zlib or gzip wrapper). Output: the decompressed bytes, exactly.
The stream ends with the final block; padding bits and any bytes after it are ignored. If the stream is malformed,
the output is the line "invalid input\n" instead, and the program must not crash. Malformed means any of: block
type 3, a stored block whose LEN and NLEN don't match, a stream that ends before its final block does, an
over-subscribed set of code lengths, a code-length repeat with nothing to repeat or that runs past the end, a
literal/length symbol 286 or 287 or a distance symbol 30 or 31, or a distance farther back than the output so far.
(Incomplete Huffman codes are not tested: decoders differ on them.)

The benchmark inputs are files of the Canterbury and Silesia corpora (downloads pinned by SHA-256), compressed at
level 6 by the zlib inside the pinned CPython; every fixture's hash is in tests/SHA256SUMS.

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
