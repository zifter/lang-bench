#!/usr/bin/env python3
"""Why is Rattle about twice as fast as Rust on binary-trees and k-nucleotide? A/B swaps that isolate one factor each.

    python3 experiments/why-rattle-fast/run.py [--runs N] [--perf]

Builds, with the benchmark's own flags (tools/harness.py), the Rust, C++, Rattle and Rattle-dialect solutions of
03-binary-trees and 04-k-nucleotide, plus a Rust k-nucleotide whose only change is the map's hasher (a port of the
default hasher of Rattle's HashMap, in rust-knuc-foldhash/). Then it times each one on the large benchmark input
with different allocators swapped in by LD_PRELOAD (Rust and C++ use the C library's malloc, so this replaces it;
Rattle's binaries are static and use Rattle's own allocator, so it doesn't touch them):

    glibc      the system's malloc (glibc), as in the benchmark
    glibc-thp  the same, with transparent huge pages for its heap (GLIBC_TUNABLES=glibc.malloc.hugetlb=1)
    mimalloc   Microsoft's mimalloc (apt: libmimalloc2.0), whose design Rattle's heap resembles
    mimalloc-thp  the same, allowed to use huge pages (MIMALLOC_ALLOW_LARGE_OS_PAGES=1), as Rattle's heap does
    jemalloc   jemalloc (apt: libjemalloc2)

Every run's output is compared with the reference. Rounds go through all configurations in shuffled order, as the
benchmark does. With --perf it also records hardware counters (perf stat) and system-call counts (strace -c) for
one run of each configuration (hardware counters need a VM with its PMU enabled). Writes results/why-rattle-fast/<machine>.json and prints a table.
"""
import argparse
import json
import os
import random
import re
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import harness  # noqa: E402

LIB = Path("/usr/lib/x86_64-linux-gnu")
ALLOCATORS = {
    "glibc": {},
    "glibc-thp": {"GLIBC_TUNABLES": "glibc.malloc.hugetlb=1"},
    "mimalloc": {"LD_PRELOAD": str(LIB / "libmimalloc.so.2")},
    "mimalloc-thp": {"LD_PRELOAD": str(LIB / "libmimalloc.so.2"), "MIMALLOC_ALLOW_LARGE_OS_PAGES": "1"},
    "jemalloc": {"LD_PRELOAD": str(LIB / "libjemalloc.so.2")},
}
# (algorithm, implementation, source folder or None for the benchmark's own, allocators to try)
CONFIGS = [
    ("binary-trees", "rust", None, list(ALLOCATORS)),
    ("binary-trees", "cpp", None, list(ALLOCATORS)),
    ("binary-trees", "rattle", None, ["own"]),
    ("binary-trees", "rattle-dialect", None, ["own"]),
    ("k-nucleotide", "rust", None, list(ALLOCATORS)),
    ("k-nucleotide", "rust-foldhash", HERE / "rust-knuc-foldhash", list(ALLOCATORS)),
    ("k-nucleotide", "cpp", None, ["glibc", "mimalloc"]),
    ("k-nucleotide", "rattle", None, ["own"]),
    ("k-nucleotide", "rattle-dialect", None, ["own"]),
]
PERF_EVENTS = "cycles,instructions,cache-misses,dTLB-load-misses,page-faults"


def build_all():
    out = {}
    for algo, impl, src, _ in CONFIGS:
        lang_impl = "rust" if impl == "rust-foldhash" else impl
        out_dir = harness.CACHE / "build" / "why-rattle-fast" / algo / impl
        cmd, _ = harness.build(algo, lang_impl, src=src, out_dir=out_dir)
        out[(algo, impl)] = cmd
    return out


def run_once(cmd, inp, expected, env_extra, wrap=()):
    env = dict(os.environ, **env_extra)
    r = subprocess.run([*wrap, *cmd, str(inp)], capture_output=True, env=env)
    if r.returncode or r.stdout != expected:
        sys.exit(f"wrong output or failure: {' '.join(cmd)} {env_extra}\n{r.stderr[-2000:].decode(errors='replace')}")
    return int(re.search(rb"time_ns=(\d+)", r.stderr).group(1)), r.stderr.decode(errors="replace")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=10)
    ap.add_argument("--warmup", type=int, default=2)
    ap.add_argument("--perf", action="store_true")
    args = ap.parse_args()
    for a in ("mimalloc", "jemalloc"):
        if not Path(ALLOCATORS[a]["LD_PRELOAD"]).exists():
            sys.exit(f"missing {ALLOCATORS[a]['LD_PRELOAD']}: apt install libmimalloc2.0 libjemalloc2")
    cmds = build_all()
    inputs = {a: harness.bench_fixture(a, "L")[:2] for a in ("binary-trees", "k-nucleotide")}
    expected = {a: p[1].read_bytes() for a, p in inputs.items()}
    jobs = [(a, i, al) for a, i, _, als in CONFIGS for al in als]
    times = {j: [] for j in jobs}
    rng = random.Random(20261220)
    for rnd in range(args.warmup + args.runs):
        rng.shuffle(jobs)
        for a, i, al in jobs:
            t, _ = run_once(cmds[(a, i)], inputs[a][0], expected[a], ALLOCATORS.get(al, {}))
            if rnd >= args.warmup:
                times[(a, i, al)].append(t / 1e6)
        print(f"round {rnd + 1}/{args.warmup + args.runs}", file=sys.stderr)
    perf = {}
    if args.perf:
        for a, i, al in sorted(times):
            env = ALLOCATORS.get(al, {})
            _, err = run_once(cmds[(a, i)], inputs[a][0], expected[a], env,
                              wrap=("perf", "stat", "-x", ",", "-e", PERF_EVENTS))
            counters = {m.group(3): float(m.group(1)) for m in re.finditer(r"^([\d.]+),([^,]*),([\w-]+)", err, re.M)}
            straced = subprocess.run(["strace", "-f", "-c", "-o", "/dev/stdout", *cmds[(a, i)], str(inputs[a][0])],
                                     capture_output=True, text=True, env=dict(os.environ, **env)).stdout
            calls = {m.group(2): int(m.group(1)) for m in re.finditer(r"^\s*[\d.]+\s+[\d.]+\s+\d+\s+(\d+)\s+(?:\d+\s+)?(\w+)$", straced, re.M)}
            perf[f"{a}|{i}|{al}"] = {"counters": counters, "syscalls": {k: v for k, v in calls.items() if k in ("mmap", "munmap", "brk", "madvise", "mremap")}}
    machine = harness.machine_info("why-rattle-fast")
    res = {"machine": {k: machine.get(k) for k in ("machine_type", "cpu", "kernel", "os")},
           "runs": args.runs, "warmup": args.warmup,
           "median_ms": {f"{a}|{i}|{al}": round(statistics.median(v), 1) for (a, i, al), v in times.items()},
           "times_ms": {f"{a}|{i}|{al}": [round(x, 2) for x in v] for (a, i, al), v in times.items()},
           "perf": perf}
    out = ROOT / "results" / "why-rattle-fast" / f"{machine.get('machine_type') or harness.platform_tag()}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1) + "\n")
    for algo in ("binary-trees", "k-nucleotide"):
        base = res["median_ms"][f"{algo}|rust|glibc"]
        print(f"\n{algo}  (median ms of {args.runs}; ratio to Rust with glibc malloc)")
        for k, v in sorted(res["median_ms"].items(), key=lambda kv: kv[1]):
            if k.startswith(algo + "|"):
                print(f"  {k.split('|', 1)[1]:<28} {v:9.1f}  {v / base:5.2f}")
    print(f"\nwrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
