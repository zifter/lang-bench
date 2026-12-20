# Binary trees in Rattle

Allocate, walk and free many perfect binary trees (the Benchmarks Game task).

Input: a text file with one integer n (0 <= n <= 24). Let min_depth = 4, max_depth = max(min_depth + 2, n).
1. Build a tree of depth max_depth + 1, count its nodes, print "stretch tree of depth D\t check: C", free it.
2. Build a long-lived tree of depth max_depth and keep it.
3. For depth = min_depth, min_depth + 2, ..., max_depth: build, count and free 2^(max_depth - depth + min_depth)
   trees of that depth; print "N\t trees of depth D\t check: SUM" with the summed node counts.
4. Print "long lived tree of depth D\t check: C" for the long-lived tree.
A tree of depth 0 is one node; a tree of depth d is a node with two subtrees of depth d - 1. Every tree must
really be allocated and walked: closed-form answers are not allowed (the judge reviews the code).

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
