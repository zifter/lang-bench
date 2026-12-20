# Claims in the article and their evidence

Every number in the article "Rattle against C++, Rust, Go and Python: seven algorithms, side by side" (zifter.dev,
2026-12-20), with the file it comes from. Times are medians of the large (L) input from the main passes,
`results/20261220T125945Z-c4-standard-8`, `results/20261220T125933Z-c4d-standard-8` and
`results/20261220T130541Z-c3-standard-8` (10 warm-up and 20 measured rounds each), unless a line says otherwise.
"Range" means the smallest and largest value over the three machine types. `python3 tools/harness.py export`
recomputes the medians.

## Speed

| Claim | Value | Evidence |
|---|---|---|
| Rattle within 17% of Rust on sieve, Base64, N-body, ChaCha20, inflate | Rattle/Rust: 0.91–0.97, 1.02–1.03, 0.93–1.17, 0.98–1.01, 0.87–0.96 | main passes |
| Rattle on binary trees and k-nucleotide | 0.51–0.58 and 0.42–0.57 of Rust | main passes |
| Rust source compiled by Rattle (dialect), binary trees / k-nucleotide | 0.57–0.59 / 0.39–0.52 of Rust | main passes, `rattle-dialect` |
| Dialect vs Rust on the other algorithms within 6% except N-body | sieve 0.96–1.00, Base64 1.03–1.06, ChaCha20 0.95–0.97, inflate 0.94–1.03; N-body 1.14–1.35 | main passes |
| Rust and C++ within 13% on four of seven | C++/Rust: sieve 0.89–0.95, Base64 0.97–1.00, ChaCha20 0.88–0.99, inflate 1.05–1.13 (with the re-measured inflate passes) | main passes |
| C++ k-nucleotide 2.1–2.7× Rust; N-body 26–38% slower | 2.12–2.68; 1.26–1.38 | main passes |
| Go ties Rust on trees and hash maps; ChaCha20 2.2–2.8× | Go/Rust trees 1.01–1.07, k-nuc 0.95–1.04, ChaCha20 2.15–2.80 | main passes |
| Go CPU time per wall second on binary trees | 2.51–2.59 | main passes, `cpu_ns`/`wall_ns` |
| Python 1.1× to 740× slower than the fastest | sieve 1.11–1.31 of C++; ChaCha20 612–740 of C++ | main passes |
| Python plain-loop sieve 7.6–23× C++ | 7.59–23.19 | main passes, `python-loops` |
| Base64: C++, Rust, Rattle 30–48 ms, 1.4–2.2 GB/s, within 6%; Go 25–30% slower than Rust | Rust 1449–2220 MB/s of text; Rattle/C++ 1.03–1.06; Go/Rust 1.25–1.30 | main passes |
| Python `binascii` 1.2–1.4× C++, loop 150–170× | 1.17–1.41; 153–166 | main passes |
| Indexed Rust 20–25% slower than `get_unchecked`; `chunks_exact` within 7% | 1.20–1.25; 1.00–1.07 | main passes |
| Binary trees: Rattle half of Rust's peak memory | 66 vs 130 MiB (C3) | main passes, `rss_bytes` |
| N-body: Rattle 5–7% faster on Intel, 17% slower on AMD; Go 63–89% slower | 0.93/0.95 vs 1.17; 1.63–1.89 | main passes |
| ChaCha20: 36–65 ms, 510–930 MB/s, within 12% | Rattle 514–830, C++ 527–931 MB/s | main passes |
| Inflate (ours): C++, Rust, Rattle within ~20%; Go 28–56% slower than Rust; pure Python 28–31× C++; Python `zlib` 1.2–1.3× faster than our Rattle | C++/Rattle 1.16–1.21; Go/Rust 1.28–1.56; 27.9–31.0; Rattle/python-stdlib 1.21–1.33 | main passes |
| Anthropic's inflate vs libdeflate in our harness: Mozilla 1.29–1.44, Dickens 1.54–1.77; 1.09 vs 0.75 GB/s (Turin), 0.74 vs 0.54 (Sapphire Rapids); zlib-ng 1.72–1.86; zlib 2.60–2.90 (Mozilla) | `vs_libdeflate`, `mb_per_s` | `results/inflate-throughput.json` (passes 20261220T2204*Z, C library drivers with calloc, commit 8e8ae7a) |
| C library drivers zero-filled 64 MiB inside the timer before the fix | libdeflate on the 149 KiB input: 16–29 ms before, 0.20–0.27 ms after | old main passes vs `results/inflate-throughput.json` |
| x86-64-v4 changes inflate by at most 4%; Anthropic/libdeflate 1.28–1.44 | max deviation 3.9% (zlib, C4D) | v4 passes 20261220T2211*Z, 20261220T221407Z |
| Anthropic's own benchmark, three machines: assembly 1.50–1.59 (zlib, warm), 1.56–1.62 (raw), 1.33–1.41 (fresh); faster variant 1.46–1.56, 1.56–1.62, 1.30–1.40; Turin at the top | their "Lead, decoding" tables, libdeflate column | `results/anthropic-zlib-benchmark/{c4,c4d,c3}-standard-8/report.md` |
| Sieve: Turin 0.23 s vs Sapphire Rapids 1.15 s (C++) | 235 and 1147 ms | main passes |
| Anthropic's zlib: over 17,000 lines of AnTT | 17,254 non-empty lines of `*.antt` under `rattle/examples/zlib` | Rattle at the commit in `tools/install-rattle.sh` |

## Why Rattle can be faster than Rust

| Claim | Value | Evidence |
|---|---|---|
| Rattle's heap is designed like mimalloc | per-thread heaps, pages, 2 MiB segments, huge pages | Rattle `library/heap/README.md` |
| Rattle's HashMap default hasher: fixed-seed folded multiply | `FoldState`/`FoldHasher` | Rattle `library/third_party/rust/core/src/hash/build.rt`, `library/third_party/wyhash/core/src/hash/fold.rt` |
| Rust + mimalloc on binary trees: 0.64–0.68 of Rust; 73 → 32 billion instructions | 0.65 / 0.64 (thp) on c4-standard-16, 0.68 on C4D; 72.83 G → 31.90 G | `results/why-rattle-fast/c4-standard-16.json`, `c4d-standard-8.json` |
| Rust with Rattle's hasher on k-nucleotide: 0.50–0.53; 29 → 12 billion instructions; with huge pages 0.42 vs Rattle 0.41 | | same files, `rust-foldhash` |
| Sieve: Rattle code executes half the instructions | 3.55 G (Rust) vs 1.95 G (dialect) | `results/why-rattle-fast/attribution-c4-standard-16.json` |
| Inflate: 25% fewer instructions; check calls Rust 1, dialect 2, Rattle 0 | 2.20 G vs 1.65 G | same file, `disasm` |
| Indexed Rust keeps 6 check calls in `decode`; plain Rattle 0 in every hot function | | same file; `results/disasm.json` |
| N-body: 234 vs 68 vector instructions | | same file |
| Plain Rattle vs dialect: 2–12% faster on sieve, trees, inflate; 7–9% slower on k-nucleotide | Rattle/dialect 0.95–0.98, 0.88–0.98, 0.92–0.93; 1.07–1.09 | main passes |

## Agent

| Claim | Value | Evidence |
|---|---|---|
| 84 of 84 native runs passed the judge; 17 of 21 Rattle | statuses | `0*/*/agent-runs/*-r[123]/metrics.json` (Opus 5.5, effort medium) |
| Native median 39–56 s, $0.21–0.29 per run | per language | same |
| Rattle passing runs: median about 3 minutes, 7 check rounds; inflate 12–19 min, $3.8–7.4; series $35 vs $28 | 191 s; 7; 744–1167 s; 3.77–7.44; 35.35 vs 27.62 | same |
| Passing Rattle run ≈3.5× the time and ≈4× the cost of Rust on the same task | median ratios 3.50 and 4.16 | same |
| Every run in every language had at least one denied tool call | 21/21 per language | same, `denied_tool_calls` |
| Rattle failures: sieve r1 and r3, N-body r3 gave_up_tooling; N-body r2 build_failed without running the check | | same, `status`, `check_runs`, transcripts |
| Go inflate r1 passed the tests but fails on dickens and mozilla | "invalid input" | `07-inflate/go/agent-runs/20261220T130938Z-r1/metrics.json` (`benchmark_wrong_output`) |
| Agent code vs reference: median 0.25 (C++), 0.43 (Rust), 0.58 (Go), 0.50 (Python), 0.96 (Rattle) | | follow-up passes, `<lang>-agent<N>` |
| Fable 5.2: 3 of 3, 33–36 min, 191–239 turns, 10–51 checks, $25.60–26.74, 7–10 denials | | `01-sieve/rattle/agent-runs/*-fable-5-2-high/metrics.json` |
| Fable sieves 4–15 ms vs 235–1,200 ms | | follow-up passes, `rattle-fable<N>` |
| Extra, uncounted runs: base64 pilot r0, two k-nucleotide r0 | notes in metrics | `02-base64/rattle/agent-runs/*-r0`, `04-k-nucleotide/rattle/agent-runs/*-r0` |

## Lines of code

| Claim | Value | Evidence |
|---|---|---|
| Rattle algorithm 1.3–2.1× Rust's lines; proofs 3–33 lines | `loc()` | `tools/harness.py loc`, export `impls.*.loc` |
| Fable sieves: 205–274 lines of code, 33–48 contracts, 86–126 proofs | | `harness.loc('sieve', 'rattle-fable<N>')` |
