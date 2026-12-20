# Why Rattle can be faster than Rust

Two experiments behind the article's section of that name.

- `run.py`: binary-trees and k-nucleotide with one factor swapped at a time. Rust and C++ with other allocators
  (LD_PRELOAD of mimalloc or jemalloc, glibc's own huge-page tunable), and a Rust k-nucleotide whose only change is
  the map's hasher: `rust-knuc-foldhash/main.rs` ports the default hasher of Rattle's `HashMap` line by line.
- `attribute.py`: every algorithm in three builds. `rust`, the same Rust source compiled by Rattle
  (`rattle-dialect`: Rattle's verified backend and its library, runtime checks still on), and plain Rattle with
  proofs. It records the program's own timer and hardware counters (perf stat), and the disassembly of the hot
  function (tools/disasm.py, on copies with `#[inline(never)]` on that function; the timed builds are unchanged).

Needs: the benchmark toolchains (tools/install-toolchains.sh, tools/install-rattle.sh, RATTLE_HOME set),
`apt install libmimalloc2.0 libjemalloc2 strace linux-tools-$(uname -r)`, `sysctl kernel.perf_event_paranoid=1`,
and for hardware counters a machine that exposes them (on Google Cloud: the instance's performance monitoring
unit, `advancedMachineFeatures.performanceMonitoringUnit: STANDARD`).

    python3 experiments/why-rattle-fast/run.py --runs 10 --perf
    python3 experiments/why-rattle-fast/attribute.py --runs 7

Results are in `results/why-rattle-fast/`: `c4-standard-16.json` and `attribution-c4-standard-16.json` (an Intel
Emerald Rapids VM with its PMU on, the machine that also ran the agent experiment), and `c4d-standard-8.json` (AMD
Turin, timings only).
