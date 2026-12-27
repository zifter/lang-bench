<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/cover-dark.png">
    <img src="assets/cover.png" alt="lang-bench: Rattle vs C++, Rust, Go and Python. A grid of algorithms by language, one dot per solution." width="840">
  </picture>
</p>

# lang-bench

**Rattle vs C++, Rust, Go and Python: the same algorithms, idiomatic code side by side, checked against
task references, timed on cloud x86, and written again from scratch by Claude Code.**

[![check](https://github.com/zifter/lang-bench/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/zifter/lang-bench/actions/workflows/check.yml)
[![links](https://github.com/zifter/lang-bench/actions/workflows/links.yml/badge.svg?branch=main)](https://github.com/zifter/lang-bench/actions/workflows/links.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)
![C++20](https://img.shields.io/badge/C%2B%2B-20-00599C?logo=cplusplus&logoColor=white)
![Rust 1.100](https://img.shields.io/badge/Rust-1.100-B7410E?logo=rust&logoColor=white)
![Go 1.27](https://img.shields.io/badge/Go-1.27-00ADD8?logo=go&logoColor=white)
![Python 3.15](https://img.shields.io/badge/Python-3.15-3776AB?logo=python&logoColor=white)
![Rattle research preview](https://img.shields.io/badge/Rattle-research%20preview-e3241b)

Six algorithms in C++, Rust, Go, Python and [Rattle](https://github.com/anthropics/rattle), each written
the way that language's developers would write it, checked against task references and timed on several
x86 cloud machines. A second experiment has an AI agent (Claude Code) write each algorithm in each language from
the same stub, and measures how long it takes, how many tokens it uses and whether the result is correct.
A seventh task, [07-inflate](07-inflate/), is not part of the language comparison: it only checks Anthropic's claim
that its verified zlib decompresses about 1.5× faster than libdeflate (see [Inflate](#inflate-a-claim-check)).

The write-up with interactive charts: [zifter.dev/posts/lang-bench](https://zifter.dev/posts/lang-bench/).

**Rattle is a research preview**: Anthropic publishes it as unmaintained and not security audited, and builds only
for x86-64 Linux. Read [What Rattle proves here](#what-rattle-proves-here) before drawing conclusions from it.

[What we found](#what-we-found) · [Quick start](#quick-start) · [The matrix](#the-matrix) ·
[Methodology](#methodology) · [Reproducibility](#reproducibility) · [Limitations](#limitations) ·
[How to cite](#how-to-cite)

## What we found

Three Google Cloud machine types (c4-standard-8, c4d-standard-8, c3-standard-8), 20 December 2026: 10 warm-up and
20 measured runs per implementation and size, the median at the largest size, ranges over the three machines.
[`results/CLAIMS.md`](results/CLAIMS.md) lists every number with the file it comes from.

- **Proved Rattle ran at about the speed of Rust** on the six algorithms of the comparison, and faster than Rust
  on all three machines on three of them. Rattle's time relative to Rust's: sieve 0.91–0.97, Base64 1.02–1.03,
  n-body 0.93–1.17, ChaCha20 0.98–1.01. On binary trees and k-nucleotide it is 0.42–0.58. Most of the gap is already present when Rattle compiles the original Rust source, without contracts;
  the experiments do not isolate the effect of proofs. Single swaps in Rust move it most of the way: substituting
  mimalloc, an allocator of similar design to Rattle's, closes 81% of
  the binary-trees gap on Intel and 66% on AMD; a port of Rattle's default hash function (not resistant to hash
  flooding) closes 82% of the k-nucleotide gap on Intel and overtakes Rattle on AMD
  ([experiments/why-rattle-fast](experiments/why-rattle-fast)). What the proofs contribute to speed is not measured.
- **Anthropic's verified inflate was 1.34–1.78× faster than libdeflate** in this harness, on three files and three
  CPUs, and 1.30–1.62× in Anthropic's own benchmark, rerun once per machine type on their tuning files
  ([results/anthropic-zlib-benchmark](results/anthropic-zlib-benchmark)).
- **Python spans three orders of magnitude.** From 1.1–1.3× the fastest on the sieve, where slice assignment
  runs in C, to 610–740× on ChaCha20, where every 32-bit operation goes through the interpreter.
- **The idiomatic C++ k-nucleotide is the outlier among compiled languages.** C++ using `std::unordered_map`
  takes 2.1–2.7× Rust's time.
- **Claude Code (Opus 5.5, effort medium) passed the judge in 72 of 72 C++, Rust, Go and Python runs and 14 of
  18 Rattle runs** on the six algorithms. In all four failed Rattle runs the agent had met a denied shell command
  and said the shell was blocked; the cause was not isolated. A passing Rattle run took a median 3.3× the time and
  4.1× the cost (API-equivalent) of the same task in Rust. A follow-up with Claude Fable 5.2 at effort high on the
  Rattle sieve passed 3 of 3, at about 35 minutes and $26 (API-equivalent) per run.

## Inflate: a claim check

[07-inflate](07-inflate/) (DEFLATE decompression, RFC 1951) is here for one question: does Anthropic's verified
zlib decoder, built from the pinned Rattle commit (`rattle-anthropic`), decompress faster than libdeflate, as
Anthropic says? It is timed against libdeflate 1.26, zlib-ng 2.3.3 and zlib 1.4 (`cpp-libdeflate`, `cpp-zlibng`,
`cpp-zlib`), on the same files and machines. Decompression is a library's job: nobody ships a hand-written
inflate, so a race between hand-written decoders in five languages would say little about the languages. The
folder still has hand-written solutions, stubs and agent runs in every language; they are the task's test
scaffolding (they keep the tests, the fixtures and the agent setup honest) and are not part of any comparison,
chart or summary number.

## Blood

[Blood](https://github.com/anomalyco/blood) 0.0.25, an early pre-alpha language, was added on 27 December 2026 and
timed in the same session as Rust and Rattle, on the same three machine types. Its time relative to Rust's: sieve
0.93–0.99, Base64 1.01–1.09, binary trees 0.48–0.65, k-nucleotide 0.92–1.12, n-body 1.00–1.11, ChaCha20 1.03–1.13.
Claude Code passed the judge in 16 of 18 Blood runs. Unlike Rattle, Blood proves nothing, and this release still
compiles some wrong programs without a warning. The numbers, build times, compiler problems and caveats are in
[`results/BLOOD.md`](results/BLOOD.md).

## Quick start

Check one implementation against its public and hidden tests (any OS with the toolchain installed):

```sh
python3 tools/harness.py check sieve rust --hidden 7
```

Run the whole runtime benchmark in Docker with the pinned toolchains (x86-64 Linux, ~30 minutes):

```sh
docker build -t lang-bench . && docker run --rm -v "$PWD:/bench" lang-bench ./run-bench.sh --label my-machine
```

Have Claude Code write one algorithm in one language and judge the result (Linux, see
[Run the agent experiment](#run-the-agent-experiment) for the one-time setup):

```sh
./run-agent.sh base64 rust
```

## The matrix

The six compared algorithms, from simple to hard, each in six languages (07-inflate, the claim check, is
described [above](#inflate-a-claim-check)). Every cell is a folder with the hand-written
solution, the stub the agent starts from, the exact prompt and the agent's runs.

| | what it stresses | C++ | Rust | Go | Python | Rattle | Blood |
|---|---|:-:|:-:|:-:|:-:|:-:|:-:|
| [01 sieve](01-sieve/) · simple | loops and arrays | [cpp](01-sieve/cpp/) | [rust](01-sieve/rust/) | [go](01-sieve/go/) | [python](01-sieve/python/) | [rattle](01-sieve/rattle/) | [blood](01-sieve/blood/) |
| [02 base64](02-base64/) · medium | byte loops with indices: bounds checks | [cpp](02-base64/cpp/) | [rust](02-base64/rust/) | [go](02-base64/go/) | [python](02-base64/python/) | [rattle](02-base64/rattle/) | [blood](02-base64/blood/) |
| [03 binary-trees](03-binary-trees/) · medium | millions of small heap objects | [cpp](03-binary-trees/cpp/) | [rust](03-binary-trees/rust/) | [go](03-binary-trees/go/) | [python](03-binary-trees/python/) | [rattle](03-binary-trees/rattle/) | [blood](03-binary-trees/blood/) |
| [04 k-nucleotide](04-k-nucleotide/) · medium | hash maps | [cpp](04-k-nucleotide/cpp/) | [rust](04-k-nucleotide/rust/) | [go](04-k-nucleotide/go/) | [python](04-k-nucleotide/python/) | [rattle](04-k-nucleotide/rattle/) | [blood](04-k-nucleotide/blood/) |
| [05 nbody](05-nbody/) · hard | floating-point physics | [cpp](05-nbody/cpp/) | [rust](05-nbody/rust/) | [go](05-nbody/go/) | [python](05-nbody/python/) | [rattle](05-nbody/rattle/) | [blood](05-nbody/blood/) |
| [06 chacha20](06-chacha20/) · hard | the RFC 8439 stream cipher: 32-bit arithmetic | [cpp](06-chacha20/cpp/) | [rust](06-chacha20/rust/) | [go](06-chacha20/go/) | [python](06-chacha20/python/) | [rattle](06-chacha20/rattle/) | [blood](06-chacha20/blood/) |

## Layout

```
01-sieve/            simple   loops and arrays
02-base64/           medium   byte loops with indices: where bounds checks show
03-binary-trees/     medium   millions of small heap objects: allocators and garbage collectors
04-k-nucleotide/     medium   hash maps
05-nbody/            hard     floating-point physics
06-chacha20/         hard     the RFC 8439 stream cipher
07-inflate/          check    DEFLATE decompression: Anthropic's verified zlib against libdeflate, zlib-ng, zlib
  README.md          the task: input, output, sizes (generated from tests/spec.py)
  tests/spec.py      input generator with fixed seeds, the reference implementation, hidden cases
  tests/public/      public inputs and expected outputs; tests/SHA256SUMS has the hash of every fixture
  <lang>/
    PROMPT.md        the exact task given to the agent (same template for every language)
    stub/            what the agent starts from: I/O, timing and printing done, the algorithm left as TODO
    solution/        the hand-written reference solution
    variants/        extra hand-written versions where they show something (see below)
    check.sh         build and run the public tests
    agent-runs/<id>/ what the agent wrote: solution, sanitized transcript, metrics.json, judge output
tools/
  harness.py         build, check, benchmark, export (standard library only)
  install-toolchains.sh   pinned C++, Rust, Go and Python toolchains, checked by SHA-256
  install-rattle.sh  builds Rattle from a pinned commit (hours)
  rattle-build.sh    builds one Rattle crate, with proofs
  install-blood.sh   the pinned Blood release (toolchains.env), checked by SHA-256
  blood-build.sh     builds one Blood package
  agent/             the agent experiment: task folder, runner helpers, judge
langs.json           how each language is built and run; a new language is an entry here plus a folder per algorithm
run-bench.sh         the runtime benchmark
run-agent.sh         one agent run
results/<run-id>/    one complete benchmark run: every observation, summaries, machine and toolchain manifest
```

Every program takes the input file as its only argument, writes the answer to stdout and `time_ns=<n>` to stderr:
the time of the algorithm itself, measured by the program around the algorithm call (no reading, parsing,
formatting or writing). The region between `BEGIN ALGORITHM` and `END ALGORITHM` is the algorithm; the rest is
the shared harness, the same in spirit in every language.

### Variants

| folder | what it shows |
|---|---|
| `01-sieve/python/variants/loops` | the sieve with plain loops instead of slice assignment: Python without its C fast paths |
| `02-base64/rust/variants/indexed` | the decoder with plain indices `text[i]`, like the C++ and Go versions: bounds-checked |
| `02-base64/rust/variants/unchecked` | the same with `get_unchecked`: no checks, the argument for safety is a comment |
| `04-k-nucleotide/blood/variants/securemap` | `std.SecureMap`, a keyed hash with a random seed like Rust's default, instead of `std.Map` |
| `02-base64/python/variants/stdlib` | `binascii`: what you would really use in Python, in C |

## Toolchains

| | version | flags |
|---|---|---|
| C++ | LLVM clang 23.1.8, libstdc++ 13 (Ubuntu 24.04) | `-std=c++20 -O3 -march=x86-64-v3` |
| Rust | 1.100.1 | `rustc --edition 2024 -C opt-level=3 -C codegen-units=1 -C panic=abort -C target-cpu=x86-64-v3` |
| Go | 1.27.5 | `go build`, `GOAMD64=v3`, default GC settings |
| Python | CPython 3.15.3 (python-build-standalone via uv 0.14.0) | |
| Rattle | commit `3237c1496bb7` of github.com/anthropics/rattle | `rattle_binary(o3 = True)`, proofs checked |
| Blood | 0.0.25, commit `427981f4d5a5` of github.com/anomalyco/blood | `blood build --release --opt 3`, `BLOOD_CPU=x86-64-v3`, through the clang above |

All x86 runs use one common instruction set, x86-64-v3 (AVX2, BMI2, FMA), so the same binary would run on every
machine type; no `-march=native`. One extra series rebuilds C, C++, Go and Rust for x86-64-v4 (AVX-512) for
07-inflate only (`LANG_BENCH_ISA=v4`); Rattle and Python binaries do not change with it.

## Run the benchmark

On a fresh x86-64 Linux machine (Ubuntu 24.04, 8+ GB of memory):

```sh
git clone https://github.com/zifter/lang-bench && cd lang-bench
sudo tools/install-toolchains.sh /opt/lang-bench      # ~3 minutes
./run-bench.sh --label my-machine                      # checks every implementation, then ~25 minutes of timing
python3 tools/harness.py summary                       # a Markdown table of the run
```

Or in Docker: `docker build -t lang-bench . && docker run --rm -v "$PWD:/bench" lang-bench ./run-bench.sh --label my-machine`.

With Rattle: build it first (`tools/install-rattle.sh`, 4 to 8 hours on 16 vCPUs and ~32 GB of memory, x86-64 Linux
with AVX2 only), then `RATTLE_HOME=~/rattle ./run-bench.sh`.

With Blood: `sudo tools/install-blood.sh`, then `LANG_BENCH_BLOOD=/opt/lang-bench/blood ./run-bench.sh`. Blood is
unaudited pre-alpha software: run it only on a throwaway machine. CI and the Docker image skip it for that reason.

What `run-bench.sh` does:

1. Checks every implementation on the public tests and on hidden tests from a fixed seed; stops on any failure.
2. Builds everything once and records the SHA-256 of every source and binary.
3. Runs 10 warm-up rounds and 20 measured rounds. In each round every (algorithm, implementation, size) job runs once,
   in a fresh process, in an order shuffled with a fixed seed, so slow drift of the machine spreads over all jobs.
4. Checks the output of every run against the reference, outside the timer. A run with a wrong answer fails the
   whole benchmark: nothing is written.
5. Writes `results/<run-id>/results.json` atomically: every observation (algorithm time, wall time, user+sys CPU
   time, peak RSS measured by GNU `time`), per-job median, quartiles, min, max and standard deviation, the toolchains, commands, machine
   (CPU model, vCPUs, memory, kernel, zone and machine type on GCE), and the fixture hashes.

Processes are not pinned to a core: Go's garbage collector runs on other threads, and pinning would change Go's
behaviour. CPU time (user + sys) is recorded next to wall time, so work on other threads shows.

## Run the agent experiment

`./run-agent.sh ALGO LANG [REPEAT]` copies the language folder's stub, `PROMPT.md`, the public tests and a checker
into a fresh task folder, runs Claude Code headless there (`claude -p`, fixed model and effort, tools limited to
reading and editing files in the folder and running `./check.sh` by configuration, no web tools; Claude Code still runs some read-only shell commands such
as `cat` and `ls` on its own, and `metrics.json` counts them), captures outgoing TCP SYN packets and UDP port 53
(DNS) traffic on the VM (flags for unexpected DNS names and network-fetch command patterns; not complete network
monitoring), then judges the result from a pristine copy: public and hidden tests with a fresh random seed, a clean
rebuild, proofs for Rattle, and a check that only the `ALGORITHM` region changed. The run folder gets the solution,
a sanitized transcript and `metrics.json` (status, wall time, turns, tool calls, `check.sh` runs, tokens, the
API-price equivalent, rate-limit waits, network summary).

It runs Claude Code as an unprivileged user (`agent` by default) who has been logged in once with `claude` and
`/login`; nothing in the repository holds a credential. Everything runs on one Linux machine: the agent, the
toolchains, the checks and the judge.

## What Rattle proves here

| Algorithm | Memory safety, no UB (whole executable) | Algorithm function terminates without panicking | Functional correctness |
|---|---|---|---|
| sieve, base64, nbody | yes | yes, `#[total]`, under its preconditions | no |
| chacha20 | yes | yes, `#[total]`; the cipher's 32-bit additions are written as wrapping additions | no |
| binary-trees | yes | no (an `assert` limits the depth; counters wrap) | no |
| k-nucleotide | yes | no | no |
| inflate (`rattle-anthropic`, Anthropic's) | yes | yes, `#![total]` | yes, within the model: what a reference decoder written from the RFCs returns, when the output fits the caller's buffer |

The `main` of each program reads files and may stop with an error; "total" covers the algorithm functions.
The trusted base is Rattle's own list: the front end that lowers source to MIR, AnTT, the x86 and Linux model
(tested against real machines, not proved), and the toolchain binary itself. See the Rattle repository's
README and `rattle/docs/THREAT_MODEL.md`.

## What Blood checks here

Blood 0.0.25 proves nothing about these programs. Its ownership checker refuses many unsafe programs, and its own
security policy says that it still accepts some. `requires` and `ensures` are checks at run time. Array bounds and
integer overflow are checked in release builds too, while a Rust release build checks only the bounds.

Two choices matter for speed:

- **Map.** `std.Map`, a SwissTable with a fixed, predictable hash; not for untrusted keys. Rust's default `HashMap`
  uses SipHash with a random seed. The `securemap` variant uses `std.SecureMap`, SipHash-1-3 with a random key. Rust
  and Rattle use slices of the input as keys. Blood's checker refused that in the forms we tried, so the Blood
  version copies each new k-mer into a key.
- **Allocator.** Blood's own runtime allocator: a cache per thread for blocks up to 4 KiB, glibc above that. Rust uses
  glibc for everything.

[`experiments/blood-probes`](experiments/blood-probes/) has small programs that show what the checker and the
compiler get wrong in this release.

## Methodology

In short; the details are in [Run the benchmark](#run-the-benchmark) and
[Run the agent experiment](#run-the-agent-experiment).

- **Correct first.** Every implementation must pass the public tests and hidden tests from a fixed seed before
  anything is timed, and every timed run's output is checked against the task's reference, byte for byte except
  n-body (two energies to an absolute tolerance of 1e-8). The inflate reference uses CPython's `zlib`, so the
  check of the `cpp-zlib` driver is not independent. A wrong answer fails the whole benchmark.
- **Time the algorithm, not the I/O.** Each program measures only the call between `BEGIN ALGORITHM` and
  `END ALGORITHM` and reports it as `time_ns`. Wall time, CPU time and peak RSS are recorded next to it.
- **Fresh processes, shuffled order.** Warm-up rounds, then measured rounds; in each round every job runs once
  in a fresh process, in an order shuffled with a fixed seed, so drift of the machine spreads over all jobs.
- **One instruction set everywhere.** x86-64-v3 for every compiled language, no `-march=native`, so the same
  binary runs on every machine type; the only exception is the labelled x86-64-v4 series for 07-inflate.
- **The agent gets the same task in every language.** The same stub and prompt template for every language,
  permissions configured for file access inside its task folder and `./check.sh` as the only shell command (Claude
  Code also ran some read-only commands on its own), no web tools, outgoing TCP SYN and DNS traffic captured on the
  VM (flags for unexpected DNS names and network-fetch command patterns; not complete network monitoring); then a judge reruns the tests with a fresh seed
  on a pristine copy and checks that only the algorithm region changed.

## Reproducibility

- **Pinned toolchains.** [`tools/install-toolchains.sh`](tools/install-toolchains.sh) installs exact versions. It
  checks the LLVM, Go and uv downloads and the libdeflate, zlib and zlib-ng archives against pinned SHA-256 sums;
  it fetches rustup without such a check and leaves installing Rust and CPython to rustup and uv. The
  [`Dockerfile`](Dockerfile) wraps it. Rattle is built from a
  pinned commit by [`tools/install-rattle.sh`](tools/install-rattle.sh), which also fetches Bazelisk and rustup
  without a hash check; set `RATTLE_HOME` (for example `export RATTLE_HOME="$HOME/rattle"`) or the harness skips
  Rattle.
- **Pinned inputs.** Inputs are generated from fixed seeds and every fixture's SHA-256 is in
  `<algo>/tests/SHA256SUMS`, so a change in a generator, or in Python's `random`, is caught instead of
  silently changing the benchmark.
- **Self-describing results.** Each `results/<run-id>/results.json` holds every observation together with the
  machine, the toolchain versions, the exact build and run commands, and the SHA-256 of every source and binary.
- **Checked on every push.** [CI](.github/workflows/check.yml) installs the pinned toolchains, verifies the
  fixtures, runs every implementation on public and hidden tests, and checks that every stub still fails them.
- **Agent runs are kept whole.** Each run folder has the code the agent wrote, a sanitized transcript, the judge's
  output and `metrics.json`.

## Limitations

- These are comparisons of particular implementations on particular machines, not verdicts on languages.
  Idiomatic code in one language may use a different data structure than in another (for example, C++ hashes
  `std::string_view` keys, Rust uses SipHash by default, Python's `Counter` runs in C).
- Single-threaded, x86-64 only, on Google Cloud. Other CPUs (Arm in particular), other clouds and bare metal
  may rank things differently.
- Cloud machines share hosts. Two passes on the same machine type can differ in absolute time (by up to 1.7× on
  the memory-bound sieve so far); ratios within one pass are steadier. Each machine type is measured in more
  than one pass, at different times.
- Each job is a small number of measured runs (the count is in each `results.json`, with the quartiles): read
  a difference of a few percent together with the quartiles.
- The agent experiment uses one model at one effort setting, a few repeats per cell, and the agent's own
  stochasticity. Rattle is new, so a model has seen far less Rattle than C++ or Python; the agent gets read
  access to Rattle's documentation for that reason.
- Blood was measured a week after the other languages, next to Rust and Rattle only. Compare it with those two from
  the same session, not with the December numbers of C++, Go and Python.
- Benchmark implementations, not production code. Do not use the ChaCha20 here for anything: use a vetted library.

## How to cite

GitHub's **Cite this repository** button (from [`CITATION.cff`](CITATION.cff)) gives APA and BibTeX. Or:

```bibtex
@software{strakachuk_lang_bench_2026,
  author = {Strakachuk, Aleh},
  title  = {lang-bench: Rattle vs C++, Rust, Go and Python},
  year   = {2026},
  url    = {https://github.com/zifter/lang-bench}
}
```

## Contributing

Faster idiomatic solutions, bugs in references, results that do not reproduce and missing caveats are all
welcome: see [CONTRIBUTING.md](CONTRIBUTING.md), and please follow the [Code of Conduct](CODE_OF_CONDUCT.md).
Security problems go through [SECURITY.md](SECURITY.md), not public issues.

## License

Apache-2.0. Rattle is © Anthropic PBC, Apache-2.0, and is not included in this repository. The Geist fonts in
`assets/fonts/` are © Vercel under the SIL Open Font License 1.1.
