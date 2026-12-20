<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/cover-dark.png">
    <img src="assets/cover.png" alt="lang-bench: Rattle vs C++, Rust, Go and Python. A grid of algorithms by language, one dot per solution." width="840">
  </picture>
</p>

# lang-bench

**Rattle vs C++, Rust, Go and Python: the same algorithms, idiomatic code side by side, checked against
independent references, timed on cloud x86, and written again from scratch by Claude Code.**

[![check](https://github.com/zifter/lang-bench/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/zifter/lang-bench/actions/workflows/check.yml)
[![links](https://github.com/zifter/lang-bench/actions/workflows/links.yml/badge.svg?branch=main)](https://github.com/zifter/lang-bench/actions/workflows/links.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)
![C++20](https://img.shields.io/badge/C%2B%2B-20-00599C?logo=cplusplus&logoColor=white)
![Rust 1.100](https://img.shields.io/badge/Rust-1.100-B7410E?logo=rust&logoColor=white)
![Go 1.27](https://img.shields.io/badge/Go-1.27-00ADD8?logo=go&logoColor=white)
![Python 3.15](https://img.shields.io/badge/Python-3.15-3776AB?logo=python&logoColor=white)
![Rattle research preview](https://img.shields.io/badge/Rattle-research%20preview-e3241b)

The same algorithms in C++, Rust, Go, Python and [Rattle](https://github.com/anthropics/rattle), each written
the way that language's developers would write it, checked against independent references and timed on several
x86 cloud machines. A second experiment has an AI agent (Claude Code) write each algorithm in each language from
the same stub, and measures how long it takes, how many tokens it uses and whether the result is correct.

<!-- TODO(article): link the write-up with interactive charts here, in CITATION.cff and as the
     repository homepage once it is published. Until then it is unlisted: do not link it. -->

**Rattle is a research preview**: Anthropic publishes it as unmaintained and not security audited, and builds only
for x86-64 Linux. Read [What Rattle proves here](#what-rattle-proves-here) before drawing conclusions from it.

[What we found](#what-we-found) · [Quick start](#quick-start) · [The matrix](#the-matrix) ·
[Methodology](#methodology) · [Reproducibility](#reproducibility) · [Limitations](#limitations) ·
[How to cite](#how-to-cite)

## What we found

> [!NOTE]
> **Preliminary.** Four passes on three Google Cloud machine types (c4-standard-8 twice, c4d-standard-8,
> c3-standard-8), 20 December 2026: the median of 5 runs at the largest size, as ratios to the fastest
> implementation in the same pass. Rattle and the agent experiment are not in these numbers yet. This section
> will be replaced by the final results; the raw data is in [`results/`](results/).

- **Python spans three orders of magnitude.** From 1.1–1.3× the fastest on the sieve, where slice assignment
  runs in C, to 610–740× on ChaCha20, where every 32-bit operation goes through the interpreter. The same sieve
  with plain loops is 7.5–24×.
- **The idiomatic C++ k-nucleotide is the outlier among compiled languages.** With `std::unordered_map` it is
  2.2–2.7× behind Rust and Go, and Python's `Counter` is only 1.2–1.3× behind it.
- **Bounds checks cost something, but not much.** The Rust Base64 decoder with plain indices is 21–25% slower
  than the same code with `get_unchecked`; the idiomatic Rust solution is 2–8% behind it.
- **Rust is fastest on floating point.** On n-body, C++ is 1.3–1.4× and Go 1.6–1.9× behind it. On binary
  trees Rust and Go are level and C++ is 1.2–1.3× behind.
- **Rattle:** _TODO after the Rattle runs: runtime against the others, and what the proofs cost in code and
  build time._
- **Claude Code writing each one:** _TODO after the agent runs: pass rate, time and tokens per language,
  and how the agent's code compares with the hand-written solutions._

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

The algorithms, from simple to hard, each in five languages. Every cell is a folder with the hand-written
solution, the stub the agent starts from, the exact prompt and the agent's runs.

| | what it stresses | C++ | Rust | Go | Python | Rattle |
|---|---|:-:|:-:|:-:|:-:|:-:|
| [01 sieve](01-sieve/) · simple | loops and arrays | [cpp](01-sieve/cpp/) | [rust](01-sieve/rust/) | [go](01-sieve/go/) | [python](01-sieve/python/) | [rattle](01-sieve/rattle/) |
| [02 base64](02-base64/) · medium | byte loops with indices: bounds checks | [cpp](02-base64/cpp/) | [rust](02-base64/rust/) | [go](02-base64/go/) | [python](02-base64/python/) | [rattle](02-base64/rattle/) |
| [03 binary-trees](03-binary-trees/) · medium | millions of small heap objects | [cpp](03-binary-trees/cpp/) | [rust](03-binary-trees/rust/) | [go](03-binary-trees/go/) | [python](03-binary-trees/python/) | [rattle](03-binary-trees/rattle/) |
| [04 k-nucleotide](04-k-nucleotide/) · medium | hash maps | [cpp](04-k-nucleotide/cpp/) | [rust](04-k-nucleotide/rust/) | [go](04-k-nucleotide/go/) | [python](04-k-nucleotide/python/) | [rattle](04-k-nucleotide/rattle/) |
| [05 nbody](05-nbody/) · hard | floating-point physics | [cpp](05-nbody/cpp/) | [rust](05-nbody/rust/) | [go](05-nbody/go/) | [python](05-nbody/python/) | [rattle](05-nbody/rattle/) |
| [06 chacha20](06-chacha20/) · hard | the RFC 8439 stream cipher: 32-bit arithmetic | [cpp](06-chacha20/cpp/) | [rust](06-chacha20/rust/) | [go](06-chacha20/go/) | [python](06-chacha20/python/) | [rattle](06-chacha20/rattle/) |

## Layout

```
01-sieve/            simple   loops and arrays
02-base64/           medium   byte loops with indices: where bounds checks show
03-binary-trees/     medium   millions of small heap objects: allocators and garbage collectors
04-k-nucleotide/     medium   hash maps
05-nbody/            hard     floating-point physics
06-chacha20/         hard     the RFC 8439 stream cipher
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
| `02-base64/python/variants/stdlib` | `binascii`: what you would really use in Python, in C |

## Toolchains

| | version | flags |
|---|---|---|
| C++ | LLVM clang 23.1.8, libstdc++ 13 (Ubuntu 24.04) | `-std=c++20 -O3 -march=x86-64-v3` |
| Rust | 1.100.1 | `rustc --edition 2024 -C opt-level=3 -C codegen-units=1 -C panic=abort -C target-cpu=x86-64-v3` |
| Go | 1.27.5 | `go build`, `GOAMD64=v3`, default GC settings |
| Python | CPython 3.15.3 (python-build-standalone via uv 0.14.0) | |
| Rattle | commit `3237c1496bb7` of github.com/anthropics/rattle | `rattle_binary(o3 = True)`, proofs checked |

All x86 runs use one common instruction set, x86-64-v3 (AVX2, BMI2, FMA), so the same binary would run on every
machine type; no `-march=native`.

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
reading and editing files in the folder and running `./check.sh`, no web tools), logs every DNS query and TCP
connection, then judges the result from a pristine copy: public and hidden tests with a fresh random seed, a clean
rebuild, proofs for Rattle, and a check that only the `ALGORITHM` region changed. The run folder gets the solution,
a sanitized transcript and `metrics.json` (status, wall time, turns, tool calls, `check.sh` runs, tokens, the
API-price equivalent, rate-limit waits, network summary).

It runs Claude Code as an unprivileged user (`agent` by default) who has been logged in once with `claude` and
`/login`; nothing in the repository holds a credential. Everything runs on one Linux machine: the agent, the
toolchains, the checks and the judge.

## What Rattle proves here

TODO after the Rattle runs: per algorithm, the contract of each function, what the proofs cover (memory safety,
no overflow, no out-of-bounds index, termination, functional correctness against a spec) and what they don't.
The trusted base is Rattle's own list: the front end that lowers source to MIR, AnTT, the x86 and Linux model
(tested against real machines, not proved), and the toolchain binary itself. See the Rattle repository's
README and `rattle/docs/THREAT_MODEL.md`.

## Methodology

In short; the details are in [Run the benchmark](#run-the-benchmark) and
[Run the agent experiment](#run-the-agent-experiment).

- **Correct first.** Every implementation must pass the public tests and hidden tests from a fixed seed before
  anything is timed, and every timed run's output is checked against an independent reference. A wrong answer
  fails the whole benchmark.
- **Time the algorithm, not the I/O.** Each program measures only the call between `BEGIN ALGORITHM` and
  `END ALGORITHM` and reports it as `time_ns`. Wall time, CPU time and peak RSS are recorded next to it.
- **Fresh processes, shuffled order.** Warm-up rounds, then measured rounds; in each round every job runs once
  in a fresh process, in an order shuffled with a fixed seed, so drift of the machine spreads over all jobs.
- **One instruction set everywhere.** x86-64-v3 for every compiled language, no `-march=native`, so the same
  binary runs on every machine type.
- **The agent gets the same task in every language.** The same stub and prompt template for every language,
  file access only inside its task folder, only `./check.sh` to run, no web; then a judge reruns the tests with a
  fresh seed on a pristine copy and checks that only the algorithm region changed.

## Reproducibility

- **Pinned toolchains.** [`tools/install-toolchains.sh`](tools/install-toolchains.sh) installs exact versions and
  checks every download against its SHA-256; the [`Dockerfile`](Dockerfile) wraps it. Rattle is built from a
  pinned commit by [`tools/install-rattle.sh`](tools/install-rattle.sh).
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
