# Claims in the article and their evidence

Every number in the article "Rattle against C++, Rust, Go and Python: seven algorithms, side by side" (zifter.dev,
2026-12-20), with the file it comes from.

Defaults, unless a line says otherwise: the median time of the largest (L) input, for the reference solution,
built for x86-64-v3, from the main passes `results/20261220T125945Z-c4-standard-8`,
`results/20261220T125933Z-c4d-standard-8` and `results/20261220T130541Z-c3-standard-8` (10 warm-up and 20 measured
rounds each, one VM per machine type). Inflate figures for the C libraries and the corrected same-pass comparison
come from `results/20261220T2204*Z-*` (calloc drivers, commit 8e8ae7a). "Range" is the smallest and largest value
over the three machine types. The charts use `tools/harness.py export`: per job, the median of the medians of the
passes that ran the same source, and quartiles of all their observations pooled.

## Speed

| Claim | Value | Evidence |
|---|---|---|
| Rattle faster than Rust on all three machines on sieve, binary trees, k-nucleotide, inflate | Rattle/Rust 0.91–0.97, 0.51–0.58, 0.42–0.57, 0.87–0.96 | main passes |
| Rattle 2–3% slower on Base64, within 2% on ChaCha20, 7% faster to 17% slower on N-body | 1.02–1.03; 0.98–1.01; 0.93–1.17 (17.4% on C4D) | main passes |
| Rust source compiled by Rattle (dialect), binary trees / k-nucleotide | 0.57–0.59 / 0.39–0.52 of Rust | main passes, `rattle-dialect` |
| C++ times differ from Rust's by at most about 12% on four of seven (largest 12.19%, ChaCha20 on C4D) | C++/Rust: sieve 0.89–0.95, Base64 0.97–1.00, ChaCha20 0.88–0.99, inflate 1.06–1.11 (chart aggregation) | export |
| C++ using `std::unordered_map` takes 2.1–2.7× Rust's time; C++ N-body 26–38% slower | 2.12–2.68; 1.26–1.38 | main passes |
| Go ties Rust on trees and hash maps; ChaCha20 2.2–2.8× Rust's time | Go/Rust trees 1.01–1.07, k-nuc 0.95–1.04, ChaCha20 2.15–2.80 | main passes |
| Go CPU time per wall second on binary trees | 2.51–2.59 | main passes, `cpu_ns`/`wall_ns` |
| Python 1.1× to 740× the fastest | sieve 1.11–1.31 of C++; ChaCha20 612–740 of C++ | main passes |
| Python plain-loop sieve 7.6–23× C++ | 7.59–23.19 | main passes, `python-loops` |
| Sieve: C++, Rust, Go, Rattle and its dialect within 13% | slowest/fastest 1.05 (C3) to 1.13 (C4) | main passes |
| Base64: C++, Rust, Rattle 30–48 ms, 1.4–2.2 GB/s, within 6%; Go 25–30% slower than Rust | Rust 1449–2220 MB/s of text; Rattle/C++ 1.03–1.06; Go/Rust 1.25–1.30 | main passes |
| Python `binascii` 1.2–1.4× C++, loop 150–170× | 1.17–1.41; 153–166 | main passes |
| Indexed Rust 20–25% slower than `get_unchecked`; `chunks_exact` within 7%; Rattle 2–3% slower than idiomatic Rust | 1.20–1.25; 1.00–1.07; 1.02–1.03 | main passes |
| Binary trees: Rattle half of Rust's peak memory | 66 vs 130 MiB (C3) | main passes, `rss_bytes` |
| N-body: Rattle 5–7% faster on Intel, 17% slower on AMD; Go 63–89% slower | 0.93/0.95 vs 1.17; 1.63–1.89 | main passes |
| ChaCha20: 36–65 ms, 510–930 MB/s, C++/Rust/Rattle within 14% | Rattle 514–830, C++ 527–931 MB/s; slowest/fastest up to 1.139 (C4D) | main passes |
| Inflate (ours): 139–278 lines; C++, Rust, Rattle within ~20%; Go 26–56% slower than Rust; pure Python 28–31× C++ (main passes; 28.0–31.4× in the chart aggregation); Python `zlib` 1.2–1.3× faster than our Rattle | C++/Rattle 1.16–1.21; Go/Rust 1.26–1.56 (chart); 27.9–31.0; Rattle/python-stdlib 1.21–1.33 | main passes, export `loc` |
| AMD Turin usually fastest, up to 5× on the sieve; exceptions | sieve C++ 235 vs 1147 ms; Rattle k-nucleotide 1756 (C4D) vs 1642 ms (C4); Go ChaCha20 115.1 vs 114.1 ms | main passes |
| Anthropic's inflate vs libdeflate, corrected same pass, 20 runs each: Mozilla 1.34–1.45, Dickens 1.63–1.78, Alice 1.42–1.52; geometric means 1.46 (C4), 1.58 (C4D), 1.49 (C3); zlib-ng 1.74–1.87, zlib 2.70–2.91 on Mozilla | medians per file | `results/20261220T2204*Z-*` |
| The inflate chart pools the corrected pass with the earlier pass for unchanged programs: Anthropic n=40, C libraries n=20, Mozilla 1.29–1.44 | `vs_libdeflate`, `mb_per_s` | `results/inflate-throughput.json`, export |
| 1.09 vs 0.75 GB/s (Turin), 0.74 vs 0.54 (Sapphire Rapids) on Mozilla | 51,220,480 output bytes | `results/inflate-throughput.json`, `07-inflate/tests/spec.py` OUTPUT_BYTES |
| C library drivers zero-filled 64 MiB inside the timer before the fix | libdeflate on the 149 KiB input: 16–29 ms before, 0.20–0.27 ms after | old main passes vs corrected passes |
| x86-64-v4 (07-inflate only, inflate explorer only): C, C++, Go and Rust get v4 flags; Rattle binaries identical, Python unchanged; corrected v3 vs v4 passes within 4% on every file | max change S 2.4%, M 3.7%, L 3.9%; the chart combines two passes per ISA for unchanged programs (n=40) and the corrected pass alone for each C library (n=20); there the unchanged dialect binary shifts 6.7% on S (C4: 0.98350 vs 0.91792 ms, medians of the pass medians), against 1.8% between the corrected passes alone, so that shift is not due to recompiling | `results/20261220T2204*Z-*` vs `20261220T2211*Z-*`, `20261220T221407Z-*`; `langs.json`, `tools/harness.py` `isa_flags` |
| Anthropic's own benchmark, once per machine type, 12 Silesia files × 10 settings: zlib warm 1.46–1.59, raw 1.56–1.62, fresh process 1.30–1.41 (builds "faster" and "assembly"); Turin at the top; fresh-process rattle-faster loses 3 of 120 comparisons on C4 | their "Lead, decoding" tables, libdeflate column; `timings.csv` | `results/anthropic-zlib-benchmark/{c4,c4d,c3}-standard-8/` |
| Both upstream builds call the same inflate implementation | | Rattle `examples/zlib/variants/{faster,assembly}/src/lib.rt` |
| `#[never_panics]`: the function doesn't panic; `#[total]`: it doesn't panic and terminates if no thread is starved (total code does no IO); both under the stated preconditions; explicit wrapping arithmetic remains legal | | Rattle `docs/GUIDE.md` (contract table) and `docs/REFERENCE.md` (attribute table) at the pinned commit |
| Anthropic's zlib: over 17,000 lines of AnTT | 17,254 non-empty lines of `*.antt` under `rattle/examples/zlib` | Rattle at the commit in `tools/install-rattle.sh` |

## Why Rattle can be faster than Rust

Swaps and counters: `experiments/why-rattle-fast`. Intel: `results/why-rattle-fast/c4-standard-16.json` (swaps, 10
measured runs after 2 warm-up runs per configuration, whole-process counters) and `attribution-c4-standard-16.json`
(three builds, 7 runs each, no separate warm-up). AMD: `results/why-rattle-fast/c4d-standard-8.json` (swaps, 10
after 2, timings only; glibc huge-page requests included, mimalloc with huge pages and the ported hasher with huge
pages absent from the retained AMD run). "Huge pages" means requested, not verified. Substituting mimalloc is a similar design, not a test of
Rattle's own allocator. The experiments do not isolate the effect of proofs.

| Claim | Value | Evidence |
|---|---|---|
| Rattle's heap is designed like mimalloc | per-thread heaps, pages, 2 MiB segments, huge pages | Rattle `library/heap/README.md` |
| Rattle's HashMap default hasher: fixed-seed folded multiply | `FoldState`/`FoldHasher` | Rattle `library/third_party/rust/core/src/hash/build.rt`, `library/third_party/wyhash/core/src/hash/fold.rt` |
| Binary trees, Intel: stock Rust 3,917, mimalloc 2,562, mimalloc with huge pages 2,511, Rattle 2,252 ms; closes 81% / 84% | 3917.1, 2561.9, 2511.2, 2252.0 | `c4-standard-16.json` |
| Binary trees, AMD: 3,214, mimalloc 2,179, Rattle 1,650 ms; closes 66% | 3214.4, 2178.5, 1649.5 | `c4d-standard-8.json` |
| k-nucleotide, Intel: stock 3,794, ported hasher 1,952, with huge pages 1,592, Rattle 1,549 ms; closes 82% / 98% | 3794.2, 1951.8, 1591.9, 1549.2 | `c4-standard-16.json` |
| k-nucleotide, AMD: stock 3,184, ported hasher 1,676, Rattle 1,797 ms | 3183.7, 1675.8, 1796.6 | `c4d-standard-8.json` |
| Whole-process instructions: trees 73 → 32 billion with mimalloc; k-nucleotide 29 → 12 billion with the ported hasher; sieve 3.55 (Rust) vs 1.95 billion (dialect); inflate 2.20 (Rust) vs 1.65 billion (Rattle) | | `c4-standard-16.json`, `attribution-c4-standard-16.json` |
| Matched check call sites in the hot function: dialect 2, 0, 1, 2, 0, 0, 2 (sieve … inflate); plain Rattle 0; Rust with plain indices 6 in Base64 `decode` | static matches in `#[inline(never)]` copies | `attribution-c4-standard-16.json` (`disasm`), `tools/disasm.py` |
| Plain Rattle vs dialect: 2–12% faster on sieve, trees, inflate; 7–9% slower on k-nucleotide | Rattle/dialect 0.95–0.98, 0.88–0.98, 0.92–0.93; 1.07–1.09 | main passes |
| Dialect vs Rust: sieve and ChaCha20 up to 5% faster, inflate about equal, Base64 3–6% slower, N-body 14–35% slower | 0.96–1.00, 0.95–0.97, 0.94–1.03, 1.03–1.06, 1.14–1.35 | main passes |

## Agent

Counted runs: Opus 5.5, effort medium, repeat 1–3, not flagged (`0*/*/agent-runs/*/metrics.json` with
`repeat > 0` and `flagged` false). Shell figures are recounted from the published transcripts with
`python3 tools/agent/judge.py --recount 0*/*/agent-runs/2*/` (it updates the run folders given to it):
`check_runs` counts executions of `./check.sh` inferred from the command text, in command position (alone, in a pipeline or a list, not as an
argument such as `cat check.sh`) in shell calls that were not denied, whether the build passed or not
(not inside quotes; a list that may short-circuit still counts; `tools/agent/test_check_count.py` has the cases); `bash_denied` counts shell calls refused by the permission
rules; `bash_other_succeeded` counts shell calls that were neither denied nor errors and whose command does not
start with `./check.sh`.

| Claim | Value | Evidence |
|---|---|---|
| 84 of 84 native runs passed the judge; 17 of 21 Rattle | statuses | counted runs |
| Permissions: Read/Edit/Write in the folder, Glob, Grep, `Bash(./check.sh)`, `Bash(./check.sh *)`; web tools disabled | `allowed_tools` | `run.json`, `run-agent.sh` |
| Shell commands other than `./check.sh` succeeded in 89 of 105 runs (`bash_other_succeeded > 0`); every run had at least one denied shell command (`bash_denied > 0`) | e.g. `03-binary-trees/go/agent-runs/20261220T102520Z-r2/transcript.jsonl` lines 2–4 | transcripts |
| Network capture: outgoing TCP SYN and UDP port 53 on the VM, flags for unexpected DNS names and network-fetch command patterns; the expected list includes the agent's API and telemetry; not complete network monitoring | `network.txt` (not published), `metrics.json` `network`, `flagged` | `run-agent.sh` (tcpdump filter), `tools/agent/judge.py` (`ALLOWED_HOSTS`, `NETWORK_CMD`) |
| Native median 39–56 s, $0.21–0.29 per run; inflate 113–283 s | per language | counted runs |
| Rattle passing runs: median about 3 minutes, 7 check runs (2–24) vs 1 in each of the other languages (totals C++ 27, Rust 21, Go 11, Python 26); inflate 12–19 min, $3.8–7.4; series $35 vs $28 | 191 s; 7; 744–1167 s; 3.77–7.44; 35.35 vs 27.62 | counted runs |
| Passing Rattle run 3.5× the time and 4.2× the cost of Rust | medians over seven algorithms of (median passing Rattle run / median Rust run): 3.50 and 4.16; paired by repeat 4.00 and 4.91 | counted runs |
| Rattle failures: sieve r1 and r3, N-body r3 gave_up_tooling (stub untouched, no check run, 1/1/2 denials); N-body r2 build_failed (no check run; `MaybeNan` has no `get`) | | `status`, `check_runs`, `bash_denied`, `05-nbody/rattle/agent-runs/20261220T133643Z-r2/judge.txt` |
| Go inflate r1 passed the tests but fails on dickens and mozilla | "invalid input" | `07-inflate/go/agent-runs/20261220T130938Z-r1/metrics.json` (`benchmark_wrong_output`) |
| Agent code vs reference, pooled median over valid L-time ratios (task, repeat, machine; without Go inflate r1): C++ 0.349, Rust 0.477, Go 0.545, Python 0.513, Rattle 0.703 (63, 63, 60, 63, 51 cells) | taking each solution's median first: 0.270, 0.435, 0.577, 0.505, 0.703 | export, `<lang>-agent<N>` |
| Agent speedups: sieve 7–32×, binary trees 2–7×, ChaCha20 1.4–4× (C++, Rust, Go); Python Base64 15–27×, ChaCha20 25–27×, trees 0.83–1.01 of the reference (median 0.96); Rattle ChaCha20 2.6–4.1× | | export |
| Fable 5.2: 3 of 3, 33–36 min, 191–239 turns, 22–51 check runs, $25.60–26.74, 5–8 shell denials (7–10 in all) | 51, 31, 22 checks | `01-sieve/rattle/agent-runs/*-fable-5-2-high/metrics.json` |
| Fable sieves 4–15 ms; 29.8–147.3× faster than the reference Rattle sieve on the same machine (27.7–145.6× vs C++) | | follow-up passes, `rattle-fable<N>` |
| Extra, uncounted runs: Base64 pilot (operator corpus download), two retries of k-nucleotide repeat 3 (operator install, update check) | `note` in metrics | `02-base64/rattle/agent-runs/*-r0`, `04-k-nucleotide/rattle/agent-runs/*-r0` |

## Lines of code

| Claim | Value | Evidence |
|---|---|---|
| Rattle algorithm 1.3–2.1× Rust's lines; proofs 3–33 lines | `loc()` | `tools/harness.py loc`, export `impls.*.loc` |
| Fable sieves: 205–274 lines of code, 33–48 contracts, 86–126 proofs | | `harness.loc('sieve', 'rattle-fable<N>')` |
