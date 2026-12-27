# Blood 0.0.25 next to Rust and Rattle

Measured on 27 December 2026 with the procedure of the published runs. Blood: release 0.0.25, commit
`427981f4d5a5` (`toolchains.env`). Rust 1.100.1 and Rattle `3237c1496bb7` ran again in the same session as a control.

## Speed

Median time on the largest input relative to Rust from the same pass; below 1.00 is faster than Rust. Each value is
the mean of two passes of 10 warm-up and 20 measured rounds. The two passes differ by about 0.01 at most.

| | Blood c4 | Blood c4d | Blood c3 | Rattle c4 | Rattle c4d | Rattle c3 |
|---|--:|--:|--:|--:|--:|--:|
| sieve | 0.94 | 0.94 | 0.98 | 0.90 | 0.96 | 0.95 |
| base64 | 1.02 | 1.09 | 1.01 | 1.01 | 1.02 | 1.01 |
| binary-trees | 0.48 | 0.65 | 0.49 | 0.53 | 0.50 | 0.52 |
| k-nucleotide | 0.92 | 1.11 | 1.05 | 0.43 | 0.57 | 0.43 |
| k-nucleotide, `blood-securemap` | 1.10 | 1.29 | 1.29 | | | |
| nbody | 1.01 | 1.11 | 1.00 | 0.95 | 1.17 | 0.93 |
| chacha20 | 1.12 | 1.03 | 1.13 | 1.01 | 0.98 | 1.01 |

Passes: `20261227T225554Z` and `20261227T231322Z` (c4-standard-8), `20261227T225547Z` and `20261227T231059Z`
(c4d-standard-8), `20261227T225647Z` and `20261227T232110Z` (c3-standard-8).

- **K-nucleotide compares hash functions too.** Blood's `std.Map` has a fixed, predictable hash. Rust's default is
  SipHash with a random key; `std.SecureMap` is the closer match, and with it Blood is 10–29% slower than Rust. Rust
  and Rattle use slices of the input as keys. Blood's checker refused that in the forms we tried, so Blood copies each
  new key. Peak memory: Blood 789 MiB, Rust 612, Rattle 430.
- **Binary trees mostly measure the allocator.** Blood has its own, Rust uses glibc. That is the likely reason for
  Blood's lead, but no experiment here isolates it. Peak memory: Blood 68 MiB, Rust 130, Rattle 66.
- Blood checks integer overflow in release builds; Rust does not. The cost of that is not measured.
- ChaCha20 in Blood shows more peak memory (66 MiB, Rust 34) because its `main` copies the input before the timer.

### Did the controls move since 20 December?

Today's time divided by the time in the main December passes, same sources:

| | Rust | Rattle |
|---|---|---|
| c4 | five programs 0.91–0.94, binary-trees 1.04 | 0.91–0.95 |
| c4d | 1.00–1.03 | 1.00–1.03 |
| c3 | sieve 0.93–0.94, the rest 0.99–1.03 | sieve 0.93, the rest 0.99–1.02 |

So the c4 machine was faster this time, and the ratios are the figures to use. Rattle relative to Rust stayed within
0.02 of December everywhere except binary-trees on c4: 0.58 then, 0.53 now. The Rattle binaries are byte for byte those
of December. The Rust binaries are not, although the sources and the compiler version are the same; we did not look for
the cause.

## Agent runs

Claude Code 2.1.353, Claude Opus 5.5, effort medium, 3 runs per algorithm, on a c4-standard-16. Medians are over the
passing runs. Rust and Rattle are the published runs of 20 December.

| | passed | time | output tokens | cost (API-equivalent) | `check.sh` runs (range) |
|---|--:|--:|--:|--:|--:|
| Blood | 16 of 18 | 54 s | 5,589 | $0.54 | 1.5 (1–5) |
| Rust | 18 of 18 | 49 s | 5,394 | $0.26 | 1 (0–1) |
| Rattle | 14 of 18 | 177 s | 16,088 | $1.07 | 6.5 (2–14) |

- **Both failures come from the test setup.** In a sieve run and a binary-trees run the agent moved its shell into the
  documentation folder; after that Claude Code refused its edits to the solution. No Blood code was tested in
  either. They still count as not passed, like the December runs with denied commands. The transcripts fit the
  explanation that edit permission is relative to the current folder; we did not test it separately.
- **Documentation.** The task folder had Blood's own agent skill (`skills/blood`: `SKILL.md`, references, examples) and
  its guide (`docs/guide`), and the agent could read the whole source checkout. Rattle runs had the guide, reference and
  skills of Rattle, and its whole checkout. Rust runs had none.
- **Not quite equal.** Blood's checkout contains a Base64 decoder and a ChaCha20 cipher in its standard library. We found
  neither in Rattle's checkout. At least one ChaCha20 run (repeat 3) looked at the library's cipher.
- One pilot (Base64, repeat 0) passed in 44 s and is not counted. No run waited for a usage limit.

## Build time

Seconds on a c4-standard-16, median of 10 rounds, the range over the six programs
([`experiments/build-time`](../experiments/build-time/run.py), `build-time/c4-standard-16.json`).

| | Rust | Blood | Rattle |
|---|--:|--:|--:|
| clean build | 0.08–0.27 | 0.62–1.11 | 3.3–4.0 |
| build after a one-line edit | 0.07–0.27 | 0.19–0.74 | 3.3–3.9 |
| build with no edit | 0.07–0.27 | under 0.01 | 0.10–0.12 |
| check only, after a one-line edit | 0.02 | 0.16–0.17 | no separate command here |

**These are single-file programs of about 100 lines. The times say nothing about large projects.** Rattle checks its
proofs in every build; the other two do not do that work. The standard library is already built in all three "clean"
cases. Rust is plain `rustc`, without Cargo or incremental compilation.

## What the compiler gets wrong

Small programs in [`experiments/blood-probes`](../experiments/blood-probes/), output in
[`blood-probes.txt`](blood-probes.txt). All the problems were already reported upstream by others; we only ran them again
on 0.0.25.

| Upstream issue | On 0.0.25 |
|---|---|
| [917](https://github.com/anomalyco/blood/issues/917) | Accepted, wrong result: a borrowed argument is changed by a later argument of the same call |
| [3996](https://github.com/anomalyco/blood/issues/3996) | Accepted, wrong result: an out-of-bounds index goes unnoticed when a later operand fails |
| [5452](https://github.com/anomalyco/blood/issues/5452) | Accepted, wrong result: `?` inside `try` leaves the function instead of reaching its `catch` |
| [2439](https://github.com/anomalyco/blood/issues/2439) | The check of a tiny program takes 1.6 GB of memory |
| [1955](https://github.com/anomalyco/blood/issues/1955) | A correct program is refused |

The first two get past the checks for borrowing and bounds. We saw no memory corruption in them. Of our own eight
attempts to use memory after it was freed or moved, the checker refused seven; it accepted the eighth, and Valgrind found
nothing wrong with a longer version of it. Eight programs do not show that the checker is sound: Blood's own security policy says that it still
accepts some unsafe programs. The compiler did not crash in our work.

## Not shown here

- That Blood, Rust or Rattle is faster in general: these are six small programs, single-threaded, on x86-64.
- Why Blood is faster or slower on a program: there was no experiment like `why-rattle-fast` for it.
- Anything about later Blood releases. They come out almost daily.
