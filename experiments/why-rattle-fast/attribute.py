#!/usr/bin/env python3
"""Where does Rattle's speed against Rust come from, per algorithm? Three builds of each algorithm:

    rust            the Rust solution, rustc (LLVM) and Rust's standard library
    rattle-dialect  the same Rust source file, compiled by Rattle (its own verified backend, its library and
                    allocator); overflow and bad indices still panic, as in the Rust dialect
    rattle          plain Rattle: the algorithm rewritten with contracts and proofs, so proved checks are gone

rust -> rattle-dialect changes the compiler and the library but not the source; rattle-dialect -> rattle changes
the source and adds the proofs. For Base64 also the Rust variants with plain indices and with get_unchecked.

    python3 experiments/why-rattle-fast/attribute.py [--runs N] [ALGO...]

For each build and the large input it records the median of N runs of the program's own timer and of hardware
counters (perf stat: instructions, cycles, branches, branch misses, L1 data-cache misses, dTLB misses), and the
disassembly summary of the hot function (tools/disasm.py: instructions, conditional branches, calls to panic
paths, ud2 traps, vector instructions). Writes results/why-rattle-fast/attribution-<machine>.json.
"""
import argparse
import json
import os
import re
import shutil
import statistics
import tempfile
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import disasm  # noqa: E402
import harness  # noqa: E402

ALGOS = ["sieve", "base64", "binary-trees", "k-nucleotide", "nbody", "chacha20", "inflate"]
EXTRA = {"base64": ["rust-indexed", "rust-unchecked"]}
# The hot function of each algorithm, kept out of line for the disassembly only (timings use the unchanged builds)
HOT = {"sieve": "sieve", "base64": "decode", "binary-trees": "check", "k-nucleotide": "count", "nbody": "advance",
       "chacha20": "block", "inflate": "inflate_block"}
EVENTS = "instructions,cycles,branches,branch-misses,L1-dcache-load-misses,dTLB-load-misses"


def measure(cmd, inp, expected, runs):
    times, counters = [], {}
    for _ in range(runs):
        r = subprocess.run(["perf", "stat", "-x", ",", "-e", EVENTS, *cmd, str(inp)], capture_output=True)
        if r.returncode or r.stdout != expected:
            sys.exit(f"wrong output or failure: {' '.join(cmd)}\n{r.stderr[-2000:].decode(errors='replace')}")
        err = r.stderr.decode(errors="replace")
        times.append(int(re.search(r"time_ns=(\d+)", err).group(1)) / 1e6)
        for m in re.finditer(r"^([\d.]+),[^,]*,([\w-]+)", err, re.M):
            counters.setdefault(m.group(2), []).append(float(m.group(1)))
    return {"median_ms": round(statistics.median(times), 2), "times_ms": [round(t, 2) for t in times],
            "counters": {k: statistics.median(v) for k, v in counters.items()}}


def noinline_disasm(algo, impl):
    """The disassembly of the hot function, from a copy of the source with #[inline(never)] on it."""
    src = harness.impl_src(algo, impl)
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "src"
        shutil.copytree(src, copy)
        name, marked = HOT[algo], False
        for f in sorted(copy.rglob("*.r[st]")):
            text = f.read_text()
            new = re.sub(rf"^(\s*)((?:pub(?:\([\w:]+\))? )?fn {name}\b)", r"\1#[inline(never)]\n\1\2", text, count=1, flags=re.M)
            if new != text:
                f.write_text(new)
                marked = True
                break
        rec = disasm.analyse(algo, "rust" if impl.startswith("rust") else impl, src=copy,
                             out_dir=harness.CACHE / "build" / "why-rattle-fast" / "noinline" / algo / impl)
        rec["impl"], rec["marked_inline_never"] = impl, marked
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=7)
    ap.add_argument("--disasm-only", action="store_true", help="keep the timings in the JSON, redo the disassembly")
    ap.add_argument("algos", nargs="*", default=ALGOS)
    args = ap.parse_args()
    machine = harness.machine_info("why-rattle-fast")
    path = ROOT / "results" / "why-rattle-fast" / f"attribution-{machine.get('machine_type') or harness.platform_tag()}.json"
    if args.disasm_only:
        data = json.loads(path.read_text())
        for key, rec in data["results"].items():
            algo, impl = key.split("|")
            rec["disasm"] = noinline_disasm(algo, impl)
            d = rec["disasm"]
            print(f"{algo:13} {impl:15} {d['function']}: {d['instructions']} instr, {d['conditional_branches']} branches, "
                  f"{d['panic_calls']} panic calls, {d['traps']} traps, {d['vector_instructions']} vector", flush=True)
        path.write_text(json.dumps(data, indent=1) + "\n")
        return
    out = {}
    for algo in args.algos:
        inp, exp, _ = harness.bench_fixture(algo, "L")
        expected = exp.read_bytes()
        for impl in ["rust", "rattle-dialect", "rattle", *EXTRA.get(algo, [])]:
            cmd, _ = harness.build(algo, impl)
            rec = measure(cmd, inp, expected, args.runs)
            rec["disasm"] = noinline_disasm(algo, impl)
            out[f"{algo}|{impl}"] = rec
            c = rec["counters"]
            print(f"{algo:13} {impl:15} {rec['median_ms']:9.1f} ms  instr {c.get('instructions', 0) / 1e9:6.2f}G  "
                  f"IPC {c.get('instructions', 0) / max(c.get('cycles', 1), 1):4.2f}  "
                  f"hot fn {rec['disasm']['function']}: {rec['disasm']['instructions']} instr, "
                  f"{rec['disasm']['panic_calls']} panic calls, {rec['disasm']['traps']} traps, "
                  f"{rec['disasm']['vector_instructions']} vector", flush=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"machine": {k: machine.get(k) for k in ("machine_type", "cpu", "kernel")},
                                "runs": args.runs, "results": out}, indent=1) + "\n")
    print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
