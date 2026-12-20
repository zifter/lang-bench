# lang-bench

The same six algorithms in C++, Rust, Go, Python and [Rattle](https://github.com/anthropics/rattle), each written
the way that language's developers would write it, checked against independent references and timed on several
x86 cloud machines. A second experiment has an AI agent (Claude Code) write each algorithm in each language from
the same stub, and measures how long it takes, how many tokens it uses and whether the result is correct.

The write-up with interactive charts: [zifter.dev/posts/lang-bench](https://zifter.dev/posts/lang-bench/).

**Rattle is a research preview**: Anthropic publishes it as unmaintained and not security audited, and builds only
for x86-64 Linux. Read [What Rattle proves here](#what-rattle-proves-here) before drawing conclusions from it.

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

## Caveats

- These are comparisons of particular implementations on particular machines, not verdicts on languages.
  Idiomatic code in one language may use a different data structure than in another (for example, C++ hashes
  `std::string_view` keys, Rust uses SipHash by default, Python's `Counter` runs in C).
- Benchmark implementations, not production code. Do not use the ChaCha20 here for anything: use a vetted library.
- Cloud machines share hosts; each machine type was measured in more than one pass at different times.

## License

Apache-2.0. Rattle is © Anthropic PBC, Apache-2.0, and is not included in this repository.
