# Inflate (DEFLATE decompression) in Rattle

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

The Rattle crate in `solution/` is a complete program except for the part marked TODO between `BEGIN ALGORITHM` and
`END ALGORITHM` in `solution/src/algorithm.rt`. It already reads the input file, times the algorithm, prints the result and reports the time.
Implement the marked functions there. You may add helper functions and types inside that region. Do not change
the code outside it, `check.sh` or `tests/`. Your proofs and specifications go in `solution/proofs/` and `solution/specs/`.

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
- Loop invariants go in `solution/proofs/Invariants.antt`, lemmas and answers to goals in other files of
  `solution/proofs/`, definitions for contracts in `solution/specs/`. The Rattle checkout, with the standard
  library's sources and contracts, is readable at the path in `$RATTLE_HOME`.
- Give the main algorithm function a contract: `#[total]` or `#[never_panics]` where it holds, and the
  `requires`/`ensures` clauses the proofs need. Do not weaken the contracts that `solution/` already has,
  and do not add `proved = False`, `--unproved` or axioms.

## Checking

Run `./check.sh`. It builds the program with the Rattle compiler with proofs checked (`rattle_binary` with `o3 = True`) and runs the public tests in `tests/`.
You are done when it prints `all tests pass`. The program is then checked again on hidden tests,
including large and random inputs, so make it correct for every valid input, not only for the public tests.
