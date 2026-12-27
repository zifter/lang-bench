#!/usr/bin/env python3
"""Build times of the reference solutions of 01-06 in Rust, Rattle and Blood: a separate experiment, not part of the
runtime benchmark.

    python3 experiments/build-time/run.py --runs 10 [--impl rust,blood,rattle] [--label c4-standard-16]

Per algorithm and language, wall time of:

  clean    a release build with nothing cached from this program. The toolchain's own standard library stays built.
           Rust: rustc has no cache here. Blood: an empty BLOOD_CACHE_DIR. Rattle: a source it has not seen (a new
           constant in main), with Bazel's server and the standard library's proofs warm.
  rebuild  the release build again after a one-line edit, with the caches of the build before it.
  check    the check without a binary after a one-line edit: `rustc --emit=metadata`, `blood check`. Rattle has no
           separate command in this setup: its build is where the proofs are checked, so it has no value here.
  noop     the release build again with no edit (Rust is called as plain rustc, with no Cargo and no incremental
           cache, so it builds again).

Every tool runs in place, in one project folder, the way a developer would call it, not through tools/*-build.sh: those
copy the source and delete the old binary first, which makes Blood repeat work it would otherwise skip.

The edit adds one statement to main, just before the line that prints time_ns, and prints a number that is new in
every run, so no cache has seen the source. The algorithm's own code does not change: tools that work per function may
reuse it, and that is part of what is measured. These are programs of one file (a small crate for Rattle) of about
100 lines. The times say nothing about large projects.

Languages and algorithms are interleaved in every round, in an order shuffled with a fixed seed. Results go to
results/build-time/<label>.json: every observation, medians, the machine and the toolchains.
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
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import harness  # noqa: E402

RATTLE_WORK = Path(os.environ.get("RATTLE_WORK", Path.home() / ".cache" / "rattle-work"))
EDIT = {"rust": 'eprintln!("edit={n}");', "rattle": 'eprintln!("edit={n}");', "blood": 'std.sys.Stdio.eprintln("edit={n}")'}


def edit(src, lang, n):
    """Puts the one-line edit into main (replacing the edit of an earlier round)."""
    f = src / harness.LANGS[lang]["source"]
    lines = [x for x in f.read_text().split("\n") if "edit=" not in x]
    at = [i for i, x in enumerate(lines) if "time_ns=" in x]
    assert len(at) == 1, f"{f}: expected one time_ns line"
    indent = re.match(r"\s*", lines[at[0]]).group(0)
    lines.insert(at[0], indent + EDIT[lang].replace("{n}", str(n)))
    f.write_text("\n".join(lines))


def timed(cmd, env, cwd=None):
    t = time.perf_counter()
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=cwd)
    s = time.perf_counter() - t
    if r.returncode:
        sys.exit(f"failed: {' '.join(map(str, cmd))}\n{r.stdout[-3000:]}{r.stderr[-3000:]}")
    return round(s, 4)


def one(algo, lang, tmp, counter):
    """All four measurements of one program, in the order a developer meets them."""
    env = harness.build_env()
    cache = None
    src, out = tmp / "project", tmp / "main"
    if lang == "rattle":
        # the Bazel module that tools/rattle-build.sh made: it has to exist already (one is run first in main)
        src = RATTLE_WORK / "crate"
    shutil.rmtree(src, ignore_errors=True)
    out.unlink(missing_ok=True)
    shutil.copytree(harness.impl_src(algo, lang), src)
    if lang == "rust":
        build, cwd = harness.expand(harness.LANGS[lang]["build"], src=src, srcfile=src / "main.rs", out=out,
                                    outdir=tmp, root=ROOT, python=""), src
        check = ["rustc", "--edition", "2024", "--emit=metadata", "-o", str(tmp / "main.rmeta"), str(src / "main.rs")]
    elif lang == "blood":
        cache = Path(tempfile.mkdtemp(prefix="blood-cache-"))
        env.update(BLOOD_CACHE_DIR=str(cache), BLOOD_TOOLCHAIN="local", BLOOD_OFFLINE="1", BLOOD_CPU="x86-64-v3",
                   BLOOD_CC=re.sub(r"\+\+$", "", os.environ["CXX"]))
        blood = os.environ["LANG_BENCH_BLOOD"] + "/blood"
        build, cwd = [blood, "build", "app.main", "--release", "--opt", "3", "-o", str(out)], src
        check = [blood, "check"]
    else:
        build, cwd, check = ["bazel", "build", "--color=no", "--curses=no", "--show_result=0", "//crate:main"], RATTLE_WORK, None
    res = {}
    edit(src, lang, next(counter))
    res["clean"] = timed(build, env, cwd)
    res["noop"] = timed(build, env, cwd)
    n = next(counter)
    edit(src, lang, n)
    res["rebuild"] = timed(build, env, cwd)
    # the binary must be the edited program
    binary = RATTLE_WORK / "bazel-bin/crate/main" if lang == "rattle" else out
    fixture = sorted((harness.algo_dir(algo) / "tests" / "public").glob("*.in"))[0]
    ran = subprocess.run([str(binary), str(fixture)], capture_output=True)
    assert f"edit={n}".encode() in ran.stderr, f"{algo} {lang}: the rebuilt binary does not have the edit"
    if check:
        edit(src, lang, next(counter))
        res["check"] = timed(check, env, cwd)
    if cache:
        shutil.rmtree(cache, ignore_errors=True)
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", type=int, default=10)
    ap.add_argument("--impl", default="rust,rattle,blood")
    ap.add_argument("--algo", default="sieve,base64,binary-trees,k-nucleotide,nbody,chacha20")
    ap.add_argument("--label", required=True)
    args = ap.parse_args()
    langs, algos = args.impl.split(","), args.algo.split(",")
    # new numbers in every invocation too: Bazel remembers sources from earlier ones
    start = int(time.time()) * 10000
    counter = iter(range(start, start + 10**6))
    rng = random.Random(20261227)
    obs = []
    tmp = Path(tempfile.mkdtemp(prefix="build-time-"))
    if "rattle" in langs:  # not measured: makes the Bazel module and proves the standard library if needed
        subprocess.run([str(ROOT / "tools" / "rattle-build.sh"), str(harness.impl_src(algos[0], "rattle")), str(tmp / "main")],
                       check=True, capture_output=True)
    for lang in langs:  # not measured: starts Bazel's server, fills the file cache
        one(algos[0], lang, tmp, counter)
    for rnd in range(args.runs):
        jobs = [(a, lang) for a in algos for lang in langs]
        rng.shuffle(jobs)
        for a, lang in jobs:
            for kind, s in one(a, lang, tmp, counter).items():
                obs.append({"algo": a, "lang": lang, "kind": kind, "round": rnd, "s": s})
        print(f"round {rnd + 1}/{args.runs} done", flush=True)
    shutil.rmtree(tmp, ignore_errors=True)
    summary = {}
    for o in obs:
        summary.setdefault(o["algo"], {}).setdefault(o["lang"], {}).setdefault(o["kind"], []).append(o["s"])
    for a in summary.values():
        for kinds in a.values():
            for k, xs in kinds.items():
                kinds[k] = {"median_s": statistics.median(xs), "min_s": min(xs), "max_s": max(xs), "n": len(xs)}
    out = ROOT / "results" / "build-time" / f"{args.label}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"date": datetime.now(timezone.utc).strftime("%Y%m%d"), "runs": args.runs,
                               "machine": harness.machine_info(args.label), "toolchains": harness.toolchain_versions(langs),
                               "summary": summary, "observations": obs}, indent=1) + "\n")
    for a, by_lang in summary.items():
        for lang, kinds in by_lang.items():
            print(f"{a:14} {lang:7} " + "  ".join(f"{k} {v['median_s']:.2f} s" for k, v in kinds.items()))
    print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
