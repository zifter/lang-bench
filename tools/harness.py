#!/usr/bin/env python3
"""Builds, checks and benchmarks every implementation. One file, standard library only.

    tools/harness.py fixtures [ALGO...]                  # regenerate tests/public and tests/SHA256SUMS
    tools/harness.py check ALGO IMPL [--src DIR] [--hidden SEED]
    tools/harness.py bench [--algo A,B] [--impl X,Y] [--runs 5] [--label c4-standard-8]
    tools/harness.py export FILE                         # one JSON for the web page: code, lines, results
    tools/harness.py summary [RUN_DIR]                   # Markdown table

ALGO is a folder like 01-sieve (or just "sieve"). IMPL is a language id from langs.json (cpp, rust, go, python,
rattle, blood) or <lang>-<variant> for <algo>/<lang>/variants/<variant>/. A program gets the input file as its only
argument, writes the answer to stdout and "time_ns=<n>" to stderr: the time of the algorithm itself, measured by
the program around the algorithm call only (no reading, parsing, formatting or writing).
"""

import argparse
import hashlib
import importlib.util
import json
import os
import platform
import random
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache"
LANGS = {k: v for k, v in json.loads((ROOT / "langs.json").read_text()).items() if not k.startswith("_")}
TIMEOUT_S = 900
LINUX_X86 = sys.platform.startswith("linux") and platform.machine() in ("x86_64", "AMD64")


# ── algorithms and implementations

def algos():
    return sorted(p.name for p in ROOT.iterdir() if p.is_dir() and re.fullmatch(r"\d\d-[a-z0-9-]+", p.name))


def algo_dir(name):
    for a in algos():
        if a == name or a[3:] == name:
            return ROOT / a
    sys.exit(f"unknown algorithm {name!r}; have {', '.join(algos())}")


def spec(algo):
    path = algo_dir(algo) / "tests" / "spec.py"
    s = importlib.util.spec_from_file_location(f"spec_{path.parent.parent.name.replace('-', '_')}", path)
    mod = importlib.util.module_from_spec(s)
    s.loader.exec_module(mod)
    return mod


def impl_src(algo, impl):
    """Source folder of an implementation: <lang> is the reference solution, <lang>-<variant> a variant,
    <lang>-agent<N> the code the agent wrote in repeat N (the passing run of that repeat), <lang>-fable<N> the same
    for the Claude Fable 5.2 series."""
    lang, _, variant = impl.partition("-")
    if lang not in LANGS:
        sys.exit(f"unknown language {lang!r} in {impl!r}; add it to langs.json")
    d = algo_dir(algo) / lang
    m = re.fullmatch(r"fable(\d+)", variant)  # the separate exploratory series: Claude Fable 5.2, effort high
    if m:
        runs = sorted(d.glob(f"agent-runs/*-r{m.group(1)}-fable-5-2-high/metrics.json"))
        return runs[-1].parent / "solution" if runs else d / "agent-runs" / "missing"
    m = re.fullmatch(r"agent(\d+)", variant)
    if m:
        runs = sorted(d.glob(f"agent-runs/*-r{m.group(1)}/metrics.json"))
        return runs[-1].parent / "solution" if runs else d / "agent-runs" / "missing"
    return d / "variants" / variant if variant else d / "solution"


def agent_impls(algo, lang):
    """agent<N> implementations whose run passed the judge."""
    out = []
    for mpath in sorted((algo_dir(algo) / lang / "agent-runs").glob("*/metrics.json")):
        m = json.loads(mpath.read_text())
        if m.get("status") == "pass" and not m.get("flagged") and not m.get("benchmark_wrong_output") \
                and m.get("agent", "claude") == "claude" \
                and m.get("model") == "claude-opus-5-5" and m.get("effort") == "medium":  # the main series only
            out.append(f"{lang}-agent{m['repeat']}")
    return sorted(set(out))


def impls(algo, only=None, agent=False):
    """Implementations of an algorithm that have a source and can run on this machine."""
    out = []
    for lang, cfg in LANGS.items():
        if cfg.get("only_on") and platform_tag() not in cfg["only_on"]:
            continue
        if cfg.get("requires_env") and not os.environ.get(cfg["requires_env"]):
            continue
        cands = [lang] + [f"{lang}-{v.name}" for v in sorted((algo_dir(algo) / lang / "variants").glob("*")) if v.is_dir()]
        if agent:
            cands += agent_impls(algo, lang)
            cands += sorted({f"{lang}-fable{json.loads(p.read_text())['repeat']}"
                             for p in (algo_dir(algo) / lang / "agent-runs").glob("*-fable-5-2-high/metrics.json")
                             if json.loads(p.read_text()).get("status") == "pass"})
        for impl in cands:
            if (impl_src(algo, impl) / cfg["source"]).exists() and (not only or impl in only or lang in only):
                out.append(impl)
    return out


def platform_tag():
    arch = {"arm64": "arm64", "aarch64": "arm64", "x86_64": "x86_64", "AMD64": "x86_64"}.get(platform.machine(), platform.machine())
    return f"{'macos' if sys.platform == 'darwin' else sys.platform}-{arch}"


# ── build

ISA_LEVEL = os.environ.get("LANG_BENCH_ISA", "v3")  # v4 (AVX-512) only for the labeled 07-inflate series


def isa_flags():
    """One common instruction set on every x86 machine: x86-64-v3 (AVX2, BMI2, FMA). Elsewhere: compiler default."""
    if LINUX_X86:
        return {"c": [f"-march=x86-64-{ISA_LEVEL}"], "rust": ["-C", f"target-cpu=x86-64-{ISA_LEVEL}"],
                "env": {"GOAMD64": ISA_LEVEL}}
    return {"c": [], "rust": [], "env": {}}


def expand(cmd, **kw):
    out = []
    isa = isa_flags()
    for part in cmd:
        if part == "{isa_c}":
            out += isa["c"]
        elif part == "{isa_rust}":
            out += isa["rust"]
        else:
            out.append(part.format(**kw))
    return out


def build_env():
    env = dict(os.environ)
    env.update(isa_flags()["env"])
    env.setdefault("PYTHON", "python3")
    return env


def build(algo, impl, src=None, out_dir=None):
    """Builds one implementation; returns (run command, build record)."""
    lang = impl.split("-")[0]
    cfg = LANGS[lang]
    src = Path(src) if src else impl_src(algo, impl)
    out_dir = Path(out_dir) if out_dir else CACHE / "build" / algo_dir(algo).name / impl
    out_dir.mkdir(parents=True, exist_ok=True)
    binary = out_dir / "main"
    kw = dict(src=src, srcfile=src / cfg["source"], out=binary, outdir=out_dir, root=ROOT,
              python=build_env()["PYTHON"])
    rec = {"source_sha256": tree_sha(src)}
    if cfg.get("build"):
        cmd = expand(cfg["build"], **kw)
        extra = src / "build-flags"  # a variant that links a library: its include and library paths
        if extra.exists():
            libs = str(Path(os.environ.get("LANG_BENCH_LIBS", "/opt/lang-bench/libs")) / ISA_LEVEL)
            cmd += extra.read_text().replace("{libs}", libs).split()
        t = time.perf_counter()
        r = subprocess.run(cmd, capture_output=True, text=True, env=build_env())
        rec["build_s"] = round(time.perf_counter() - t, 2)
        rec["build_cmd"] = " ".join(shlex_quote(c) for c in cmd).replace(str(ROOT) + "/", "").replace(str(out_dir), "$OUT")
        if r.returncode:
            raise BuildError(f"build failed: {algo}/{impl}\n$ {' '.join(cmd)}\n{r.stdout[-4000:]}{r.stderr[-4000:]}")
        rec["binary_sha256"] = file_sha(binary) if binary.exists() else None
    return expand(cfg["run"], **kw), rec


class BuildError(Exception):
    pass


def shlex_quote(s):
    return s if re.fullmatch(r"[\w./=+:,@%-]+", s) else "'" + s.replace("'", "'\\''") + "'"


def file_sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_sha(d):
    h = hashlib.sha256()
    for f in sorted(p for p in Path(d).rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        h.update(str(f.relative_to(d)).encode() + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()


# ── one run

# Peak RSS on Linux comes from GNU time, which forks the program from its own small process. getrusage of a child
# of this harness would not do: Linux keeps the parent's RSS high-water mark across fork and exec, so every
# program would report at least the harness's own memory.
GNU_TIME = "/usr/bin/time" if sys.platform.startswith("linux") and Path("/usr/bin/time").exists() else None


def run_once(cmd, input_path, out_path, timeout=TIMEOUT_S):
    """Runs a program on one input. Returns a dict with its own algorithm time, wall time, CPU time and peak RSS."""
    wrap = [GNU_TIME, "-f", "maxrss_kb=%M"] if GNU_TIME else []
    with open(out_path, "wb") as out:
        t0 = time.perf_counter_ns()
        p = subprocess.Popen([*wrap, *cmd, str(input_path)], stdout=out, stderr=subprocess.PIPE, env=build_env())
        killed = threading.Event()

        def watchdog():
            if not done.wait(timeout):
                killed.set()
                p.kill()
        done = threading.Event()
        threading.Thread(target=watchdog, daemon=True).start()
        err = p.stderr.read()
        _, status, ru = os.wait4(p.pid, 0)
        wall = time.perf_counter_ns() - t0
        done.set()
        p.returncode = os.waitstatus_to_exitcode(status)
    err = err.decode(errors="replace")
    if killed.is_set():
        raise RunError(f"timeout after {timeout} s")
    if p.returncode:
        raise RunError(f"exit {p.returncode}: {err.strip()[-600:]}")
    if GNU_TIME and "maxrss_kb=" not in err:
        raise RunError("no peak RSS from GNU time")
    m = re.search(r"time_ns=(\d+)", err)
    if not m:
        raise RunError(f"no time_ns=<n> on stderr: {err.strip()[-600:]}")
    m_rss = re.search(r"maxrss_kb=(\d+)", err)
    rss = int(m_rss.group(1)) * 1024 if m_rss else ru.ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    return {"time_ns": int(m.group(1)), "wall_ns": wall, "cpu_ns": int((ru.ru_utime + ru.ru_stime) * 1e9), "rss_bytes": rss}


class RunError(Exception):
    pass


def matches(sp, expected, got):
    return sp.matches(expected, got) if hasattr(sp, "matches") else expected == got


# ── fixtures

def fixtures(args):
    for a in args.algos or algos():
        d, sp = algo_dir(a), spec(a)
        pub = d / "tests" / "public"
        if pub.exists():
            shutil.rmtree(pub)
        pub.mkdir(parents=True)
        lines = []
        for name, inp in sp.public_cases().items():
            (pub / f"{name}.in").write_bytes(inp)
            (pub / f"{name}.out").write_bytes(sp.reference(inp))
            lines += [f"{hashlib.sha256(inp).hexdigest()}  public/{name}.in", f"{file_sha(pub / f'{name}.out')}  public/{name}.out"]
        for label, size in sp.SIZES.items():
            inp = sp.bench_input(size)
            lines.append(f"{hashlib.sha256(inp).hexdigest()}  bench/{label}.in  ({size})")
        (d / "tests" / "SHA256SUMS").write_text("\n".join(lines) + "\n")
        print(f"{d.name}: {len(sp.public_cases())} public cases, {len(sp.SIZES)} bench inputs")


def bench_fixture(algo, label):
    """The benchmark input for a size label: generated once into .cache, checked against tests/SHA256SUMS."""
    sp, d = spec(algo), algo_dir(algo)
    size = sp.SIZES[label]
    path = CACHE / "fixtures" / d.name / f"{label}.in"
    want = re.search(rf"^([0-9a-f]{{64}})  bench/{label}\.in", (d / "tests" / "SHA256SUMS").read_text(), re.M).group(1)
    if not path.exists() or file_sha(path) != want:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = sp.bench_input(size)
        if hashlib.sha256(data).hexdigest() != want:
            sys.exit(f"{d.name} {label}: generated input differs from tests/SHA256SUMS (generator changed?)")
        path.write_bytes(data)
    exp = path.with_suffix(".out")
    if not exp.exists() or exp.stat().st_mtime < path.stat().st_mtime:
        exp.write_bytes(sp.reference(path.read_bytes()))
    return path, exp, size


# ── check

def check(args):
    sp = spec(args.algo)
    d = algo_dir(args.algo)
    src = Path(args.src).resolve() if args.src else None
    out_dir = Path(tempfile.mkdtemp(prefix="check-"))
    try:
        cmd, rec = build(args.algo, args.impl, src, out_dir)
    except BuildError as e:
        print(e)
        print("RESULT: build failed")
        return 2
    cases = {p.stem: p for p in sorted((d / "tests" / "public").glob("*.in"))}
    hidden = {}
    if args.hidden is not None:
        hd = out_dir / "hidden"
        hd.mkdir()
        for name, inp in sp.hidden_cases(args.hidden).items():
            (hd / f"{name}.in").write_bytes(inp)
            (hd / f"{name}.out").write_bytes(sp.reference(inp))
            hidden[name] = hd / f"{name}.in"
    failed = 0
    for kind, group in (("public", cases), ("hidden", hidden)):
        for name, inp in group.items():
            out = out_dir / f"{name}.got"
            try:
                run_once(cmd, inp, out, timeout=args.timeout)
                ok = matches(sp, inp.with_suffix(".out").read_bytes(), out.read_bytes())
                msg = "ok" if ok else "wrong output"
                if not ok and kind == "public":
                    exp, got = inp.with_suffix(".out").read_bytes(), out.read_bytes()
                    msg += f"\n      expected {len(exp)} bytes: {exp[:120]!r}\n      got      {len(got)} bytes: {got[:120]!r}"
            except RunError as e:
                ok, msg = False, str(e)
            failed += not ok
            print(f"  {kind:6} {name:24} {msg}")
    total = len(cases) + len(hidden)
    print(f"RESULT: {total - failed}/{total} passed" + ("" if failed else " — all tests pass"))
    shutil.rmtree(out_dir, ignore_errors=True)
    return 1 if failed else 0


# ── bench

def toolchain_versions(langs):
    out = {}
    for lang in langs:
        try:
            r = subprocess.run(LANGS[lang]["version"], capture_output=True, text=True, env=build_env(), cwd=ROOT)
            out[lang] = (r.stdout + r.stderr).strip().splitlines()[0]
        except (OSError, IndexError):
            out[lang] = "unknown"
    return out


def machine_info(label):
    info = {"platform": platform_tag(), "label": label, "kernel": platform.release(), "python_harness": platform.python_version()}
    if sys.platform == "darwin":
        sc = lambda k: subprocess.run(["sysctl", "-n", k], capture_output=True, text=True).stdout.strip()  # noqa: E731
        info.update(cpu=sc("machdep.cpu.brand_string"), vcpus=int(sc("hw.ncpu")), memory_gib=int(sc("hw.memsize")) // 2**30,
                    os="macOS " + subprocess.run(["sw_vers", "-productVersion"], capture_output=True, text=True).stdout.strip())
    else:
        cpuinfo = Path("/proc/cpuinfo").read_text()
        cpu = re.search(r"model name\s*:\s*(.+)", cpuinfo)
        mem = re.search(r"MemTotal:\s*(\d+)", Path("/proc/meminfo").read_text())
        osr = dict(re.findall(r'^(\w+)="?([^"\n]*)"?$', Path("/etc/os-release").read_text(), re.M)) if Path("/etc/os-release").exists() else {}
        info.update(cpu=cpu.group(1).strip() if cpu else platform.processor(), vcpus=os.cpu_count(),
                    memory_gib=round(int(mem.group(1)) / 2**20) if mem else None, os=osr.get("PRETTY_NAME", "Linux"),
                    flags_avx512=" avx512f" in cpuinfo, threads_per_core=_lscpu("Thread(s) per core"))
        gce = _gce_metadata()
        if gce:
            info.update(gce)
    return info


def _lscpu(key):
    try:
        out = subprocess.run(["lscpu"], capture_output=True, text=True).stdout
        m = re.search(rf"^{re.escape(key)}:\s*(.+)$", out, re.M)
        return m.group(1).strip() if m else None
    except OSError:
        return None


def _gce_metadata():
    """Machine type and zone from the GCE metadata server, if we run on GCE (no project id, no host names)."""
    import urllib.request
    out = {}
    for key, path in (("machine_type", "instance/machine-type"), ("zone", "instance/zone"), ("cpu_platform", "instance/cpu-platform")):
        try:
            req = urllib.request.Request(f"http://metadata.google.internal/computeMetadata/v1/{path}", headers={"Metadata-Flavor": "Google"})
            out[key] = urllib.request.urlopen(req, timeout=1).read().decode().rsplit("/", 1)[-1]
        except Exception:  # noqa: BLE001 — not on GCE
            return {}
    return out


def steal_ticks():
    try:
        return int(Path("/proc/stat").read_text().split("\n", 1)[0].split()[8])
    except (OSError, IndexError, ValueError):
        return None


def quantiles(xs):
    xs = sorted(xs)
    if len(xs) < 2:
        return xs[0], xs[0]
    q = statistics.quantiles(xs, n=4, method="inclusive")
    return q[0], q[2]


def summarize(obs):
    t = [o["time_ns"] / 1e6 for o in obs]
    q1, q3 = quantiles(t)
    return {"n": len(t), "median_ms": statistics.median(t), "q1_ms": q1, "q3_ms": q3, "min_ms": min(t), "max_ms": max(t),
            "sd_ms": statistics.stdev(t) if len(t) > 1 else None,
            "wall_median_ms": statistics.median(o["wall_ns"] / 1e6 for o in obs),
            "cpu_median_ms": statistics.median(o["cpu_ns"] / 1e6 for o in obs),
            "rss_max_mib": max(o["rss_bytes"] for o in obs) / 2**20}


def bench(args):
    sel_algos = [algo_dir(a).name for a in args.algo.split(",")] if args.algo else algos()
    only = set(args.impl.split(",")) if args.impl else None
    sizes = args.sizes.split(",") if args.sizes else ["S", "M", "L"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    label = args.label or platform_tag()
    run_id = f"{stamp}-{label}"
    # A checkpoint after every round: an interrupted run continues with --resume and loses at most one round.
    # The same seed gives the same order of every round, so a resumed run is the run it would have been.
    checkpoint = None
    if args.resume:
        checkpoint = json.loads((Path(args.resume) / "checkpoint.json").read_text())
        run_id = checkpoint["run_id"]
        args.seed, args.warmup, args.runs = checkpoint["seed"], checkpoint["warmup"], checkpoint["runs"]
    print(f"run {run_id}")

    jobs, builds, cmds = [], {}, {}
    for a in sel_algos:
        for impl in impls(a, only, agent=args.agent):
            cmd, rec = build(a, impl)
            cmds[(a, impl)] = cmd
            builds[f"{a}/{impl}"] = rec
            for label_ in sizes:
                path, exp, size = bench_fixture(a, label_)
                jobs.append((a, impl, label_, size, path, exp))
    print(f"{len(jobs)} jobs, {args.warmup} warm-up + {args.runs} measured rounds, order shuffled with seed {args.seed}")

    rng = random.Random(args.seed)
    obs, failures = (checkpoint["observations"], []) if checkpoint else ([], [])
    done = checkpoint["rounds_done"] if checkpoint else 0
    steal0 = checkpoint["steal0"] if checkpoint else steal_ticks()
    partial = ROOT / "results" / f"{run_id}.partial"
    partial.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="bench-"))
    for rnd in range(args.warmup + args.runs):
        order = jobs[:]
        rng.shuffle(order)
        if rnd < done:
            continue  # done before the interruption: the shuffle above keeps the generator in step
        for a, impl, label_, size, path, exp in order:
            out = tmp / "out"
            try:
                r = run_once(cmds[(a, impl)], path, out)
            except RunError as e:
                failures.append(f"{a}/{impl} {label_} round {rnd}: {e}")
                continue
            if not matches(spec(a), exp.read_bytes(), out.read_bytes()):
                failures.append(f"{a}/{impl} {label_} round {rnd}: wrong output ({out.stat().st_size} bytes)")
                continue
            if rnd >= args.warmup:
                obs.append({"algo": a, "impl": impl, "size": label_, "round": rnd - args.warmup, **r})
        print(f"  round {rnd + 1}/{args.warmup + args.runs} done{' (warm-up)' if rnd < args.warmup else ''}, failures so far: {len(failures)}", flush=True)
        if failures:
            break
        (partial / "checkpoint.json").write_text(json.dumps({
            "run_id": run_id, "seed": args.seed, "warmup": args.warmup, "runs": args.runs, "rounds_done": rnd + 1,
            "steal0": steal0, "observations": obs}))
    shutil.rmtree(tmp, ignore_errors=True)
    if failures:
        print("FAILED, nothing written:\n" + "\n".join(failures[:50]))
        return 1

    summary = {}
    for o in obs:
        summary.setdefault(o["algo"], {}).setdefault(o["impl"], {})[o["size"]] = None
    for a, d in summary.items():
        for impl, s in d.items():
            for label_ in s:
                s[label_] = summarize([o for o in obs if (o["algo"], o["impl"], o["size"]) == (a, impl, label_)])
    langs = sorted({i.split("-")[0] for _, i in cmds})
    steal1 = steal_ticks()
    result = {
        "run_id": run_id,
        "date": stamp[:8],
        "machine": machine_info(label),
        "toolchains": toolchain_versions(langs),
        "commands": {lang: {"build": " ".join(LANGS[lang]["build"] or []), "run": " ".join(LANGS[lang]["run"])} for lang in langs},
        "isa": {"level": f"x86-64-{ISA_LEVEL}", **isa_flags()},
        "config": {"runs": args.runs, "warmup_rounds": args.warmup, "seed": args.seed, "order": "all jobs shuffled each round",
                   "sizes": {a: spec(a).SIZES for a in sel_algos}, "timeout_s": TIMEOUT_S},
        "steal_ticks": None if steal0 is None else steal1 - steal0,
        "builds": builds,
        "fixtures": {a: (algo_dir(a) / "tests" / "SHA256SUMS").read_text() for a in sel_algos},
        "summary": summary,
        "observations": obs,
    }
    out_dir = ROOT / "results" / run_id
    (partial / "checkpoint.json").unlink(missing_ok=True)
    (partial / "results.json").write_text(json.dumps(result, indent=1) + "\n")
    partial.rename(out_dir)  # atomic: a results folder exists only for a complete, fully checked run
    print(f"wrote results/{run_id}/results.json")
    return 0


# ── lines of code

COMMENT = {"c": ("//", "/*", "*/"), "python": ("#", '"""', '"""'), "antt": ("--", "{-", "-}")}
CONTRACT = re.compile(r"^\s*(requires|ensures|invariant|decreases|prove!|ghost\b|#\[(total|never_panics|partial)\])")


def count_lines(path, style):
    """Code lines by part: harness (I/O, timing) and algorithm (between BEGIN/END ALGORITHM markers),
    contract lines in Rattle (requires/ensures/ghost/prove! and their continuation). Blank and comment-only
    lines are not counted."""
    line_c, open_c, close_c = COMMENT[style]
    parts = {"harness": 0, "algorithm": 0, "contracts": 0}
    in_algo = in_block = False
    depth = 0
    for raw in Path(path).read_text().splitlines():
        line = raw.strip()
        if "BEGIN ALGORITHM" in line:
            in_algo = True
            continue
        if "END ALGORITHM" in line:
            in_algo = False
            continue
        if in_block:
            if close_c in line:
                in_block = False
            continue
        if line.startswith(open_c) and (style != "python" or line.count('"""') == 1):
            in_block = close_c not in line[len(open_c):]
            continue
        if not line or line.startswith(line_c) or (style == "python" and line.startswith('"""') and line.count('"""') == 2):
            continue
        if depth or (path.suffix == ".rt" and CONTRACT.match(line)):
            parts["contracts"] += 1
            if not line.startswith("#["):
                depth = max(0, depth + line.count("{") - line.count("}"))
            continue
        parts["algorithm" if in_algo else "harness"] += 1
    return parts


def loc(algo, impl, src=None):
    lang = impl.split("-")[0]
    src = Path(src) if src else impl_src(algo, impl)
    if lang == "rattle":  # a crate: the harness in src/main.rs, the algorithm and its contracts in .rt files
        parts = {"harness": 0, "algorithm": 0, "contracts": 0}
        for f in sorted((src / "src").rglob("*.r[st]")):
            c = count_lines(f, "c")
            if f.suffix == ".rs" and "BEGIN ALGORITHM" not in f.read_text():
                c = {"harness": c["harness"] + c["algorithm"], "algorithm": 0, "contracts": 0}
            for k in parts:
                parts[k] += c[k]
    else:
        parts = count_lines(src / LANGS[lang]["source"], LANGS[lang]["comments"])
    for kind in ("specs", "proofs"):
        parts[kind] = sum(count_lines(f, "antt")["harness"] + count_lines(f, "antt")["algorithm"] for f in sorted((src / kind).rglob("*.antt"))) if (src / kind).exists() else 0
    return parts


# ── export for the web page

LEVELS = {"sieve": "simple", "base64": "medium", "binary-trees": "medium", "k-nucleotide": "medium",
          "nbody": "hard", "chacha20": "hard", "inflate": "hard"}
# 07-inflate is not part of the language comparison: decompression is a library's job, so the task only checks
# Anthropic's claim about its verified zlib against the C libraries. The hand-written solutions and the agent runs
# of 07-inflate stay in the repository as the task's test scaffolding; the export (the web page) leaves them out.
CLAIM_CHECK = {"inflate": {"rattle-anthropic", "cpp-libdeflate", "cpp-zlibng", "cpp-zlib"}}


def aggregate(runs):
    """Per machine type: every pass of the benchmark on it merged. For each job the median of the pass medians,
    the range of the pass medians, and quartiles of all observations pooled."""
    groups = {}
    for r in runs:
        key = r["machine"].get("machine_type") or r["machine"]["label"]
        if (r.get("isa") or {}).get("level", "x86-64-v3") != "x86-64-v3":
            key += "/" + r["isa"]["level"].rsplit("-", 1)[1]  # a separate series, e.g. c4-standard-8/v4
        groups.setdefault(key, []).append(r)
    machines = []
    for mtype, rs in groups.items():
        rs.sort(key=lambda r: r["run_id"])
        m0 = rs[-1]["machine"]
        results = {}
        keys = {(o["algo"], o["impl"], o["size"]) for r in rs for o in r["observations"]}
        for a, impl, size in sorted(keys):
            # only passes that measured the current source of this implementation (an edited one starts afresh)
            sha = lambda r: r["builds"].get(f"{a}/{impl}", {}).get("source_sha256")  # noqa: E731
            have = [r for r in rs if impl in r["summary"].get(a, {}) and size in r["summary"][a][impl]]
            same = [r for r in have if sha(r) == sha(have[-1])]
            per_pass = [r["summary"][a][impl][size] for r in same]
            obs = [o for r in same for o in r["observations"] if (o["algo"], o["impl"], o["size"]) == (a, impl, size)]
            t = sorted(o["time_ns"] / 1e6 for o in obs)
            q1, q3 = quantiles(t)
            iqr = q3 - q1
            inside = [x for x in t if q1 - 1.5 * iqr <= x <= q3 + 1.5 * iqr]
            meds = [p["median_ms"] for p in per_pass]
            results.setdefault(a[3:], {}).setdefault(impl, {})[size] = {
                "median_ms": statistics.median(meds), "pass_min_ms": min(meds), "pass_max_ms": max(meds), "passes": len(meds),
                "q1_ms": q1, "q3_ms": q3, "min_ms": t[0], "max_ms": t[-1], "n": len(t),
                # box plot (Tukey): whiskers at the most extreme runs within 1.5 IQR of the box, the rest are outliers
                "whisker_lo_ms": min(inside), "whisker_hi_ms": max(inside),
                "outliers_ms": [round(x, 4) for x in t if x < q1 - 1.5 * iqr or x > q3 + 1.5 * iqr],
                "wall_median_ms": statistics.median(o["wall_ns"] / 1e6 for o in obs),
                "cpu_median_ms": statistics.median(o["cpu_ns"] / 1e6 for o in obs),
                "rss_max_mib": max((o["rss_bytes"] for o in obs if o["rss_bytes"] is not None), default=0) / 2**20 or None}
        machines.append({
            "id": mtype, "cpu": m0.get("cpu"), "cpu_platform": m0.get("cpu_platform"), "vcpus": m0.get("vcpus"),
            "memory_gib": m0.get("memory_gib"), "os": m0.get("os"), "kernel": m0.get("kernel"),
            "threads_per_core": m0.get("threads_per_core"), "avx512": m0.get("flags_avx512"),
            "passes": [{"run_id": r["run_id"], "zone": r["machine"].get("zone"), "steal_ticks": r.get("steal_ticks"),
                        "runs": r["config"]["runs"]} for r in rs],
            "toolchains": rs[-1]["toolchains"], "commands": rs[-1]["commands"], "results": results})
    order = ["c4-standard-8", "c4d-standard-8", "c3-standard-8"]
    machines.sort(key=lambda m: order.index(m["id"]) if m["id"] in order else len(order))
    return machines


def agent_results(algo):
    """Every agent run of an algorithm, per language: metrics and the code the agent wrote."""
    out = {}
    for lang in LANGS:
        runs = []
        for d in sorted((algo_dir(algo) / lang / "agent-runs").glob("*/metrics.json")):
            m = json.loads(d.read_text())
            src = d.parent / "solution"
            files = {str(f.relative_to(src)): f.read_text() for f in sorted(src.rglob("*")) if f.is_file()}
            keep = ("run_id", "repeat", "status", "wall_s", "wall_s_without_rate_limit", "duration_api_s", "turns",
                    "tool_calls", "check_runs", "denied_tool_calls", "usage", "cost_usd_api_equivalent", "loc",
                    "flagged", "integrity", "rate_limit_wait_s", "agent", "model", "effort", "claude_code", "agent_timed_out", "note",
                    "benchmark_wrong_output", "check_attempts", "bash_denied", "bash_other_succeeded")
            runs.append({**{k: m.get(k) for k in keep}, "files": files})
        if runs:
            out[lang] = runs
    return out


def export(args):
    runs = [json.loads(p.read_text()) for p in sorted((ROOT / "results").glob("*/results.json"))]
    out = {"langs": {k: {"name": v["name"]} for k, v in LANGS.items()}, "algos": [], "machines": aggregate(runs)}
    for m in out["machines"]:
        for a, keep in CLAIM_CHECK.items():
            if a in m["results"]:
                m["results"][a] = {i: v for i, v in m["results"][a].items() if i in keep}
    for a in algos():
        sp = spec(a)
        entry = {"id": a[3:], "dir": a, "level": LEVELS.get(a[3:]), "sizes": sp.SIZES, "doc": (sp.__doc__ or "").strip(),
                 "output_bytes": getattr(sp, "OUTPUT_BYTES", None),
                 "impls": {}, "agent": {} if a[3:] in CLAIM_CHECK else agent_results(a), "claim_check": a[3:] in CLAIM_CHECK}
        measured_impls = {i for m in out["machines"] for i in m["results"].get(a[3:], {})}
        for impl in all_impls_anywhere(a):
            if a[3:] in CLAIM_CHECK and impl not in CLAIM_CHECK[a[3:]]:
                continue
            lang = impl.split("-")[0]
            if lang == "rattle" and impl not in measured_impls:
                continue  # a Rattle crate is shown once it has been built, proved and measured
            src = impl_src(a, impl)
            files = {}
            for f in sorted(src.rglob("*")):
                if f.is_file() and f.suffix in (".rt", ".rs", ".cpp", ".go", ".py", ".antt", ".blood") and "__pycache__" not in f.parts:
                    files[str(f.relative_to(src))] = f.read_text()
            main = LANGS[lang]["source"]
            files = {main: files.pop(main), **files}
            entry["impls"][impl] = {"lang": lang, "files": files, "loc": loc(a, impl)}
        out["algos"].append(entry)
    disasm = ROOT / "results" / "disasm.json"
    if disasm.exists():
        out["disasm"] = json.loads(disasm.read_text())
    Path(args.file).write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"wrote {args.file}: {len(out['algos'])} algorithms, {len(out['machines'])} machine types, {len(runs)} passes")


def all_impls_anywhere(algo):
    """Every implementation with a source, whatever the platform (Rattle sources are shown on every machine)."""
    out = []
    for lang, cfg in LANGS.items():
        for impl in [lang] + [f"{lang}-{v.name}" for v in sorted((algo_dir(algo) / lang / "variants").glob("*")) if v.is_dir()]:
            if (impl_src(algo, impl) / cfg["source"]).exists():
                out.append(impl)
    return out


def inflate_summary(args):
    """results/inflate-throughput.json: decompression throughput of every 07-inflate implementation, per machine type
    and instruction-set series, with the ratio to libdeflate. For charts outside the page (e.g. a LinkedIn image)."""
    runs = [json.loads(p.read_text()) for p in sorted((ROOT / "results").glob("*/results.json"))]
    sp = spec("inflate")
    out = {"algorithm": "07-inflate", "unit": "MB/s of decompressed output (10^6 bytes per second), median of runs",
           "inputs": {k: {"file": v, "output_bytes": sp.OUTPUT_BYTES[k]} for k, v in sp.SIZES.items()},
           "reference": "cpp-libdeflate (libdeflate 1.26)", "series": []}
    for m in aggregate([r for r in runs if "07-inflate" in r["summary"]]):
        res = m["results"].get("inflate", {})
        series = {"machine": m["id"], "cpu": m["cpu"], "cpu_platform": m.get("cpu_platform"), "avx512": m.get("avx512"),
                  "passes": [p["run_id"] for p in m["passes"]], "implementations": {}}
        for impl, sizes in sorted(res.items()):
            row = {}
            for k, c in sizes.items():
                mbs = sp.OUTPUT_BYTES[k] / (c["median_ms"] / 1e3) / 1e6
                base = res.get("cpp-libdeflate", {}).get(k)
                row[k] = {"median_ms": round(c["median_ms"], 3), "mb_per_s": round(mbs, 1), "n": c["n"],
                          "vs_libdeflate": round(base["median_ms"] / c["median_ms"], 3) if base else None}
            series["implementations"][impl] = row
        out["series"].append(series)
    (ROOT / "results" / "inflate-throughput.json").write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote results/inflate-throughput.json: {len(out['series'])} series")


def summary_cmd(args):
    paths = [Path(args.run) / "results.json"] if args.run else sorted((ROOT / "results").glob("*/results.json"))
    for p in paths:
        r = json.loads(p.read_text())
        m = r["machine"]
        print(f"\n### {r['run_id']}\n\n{m.get('machine_type', m['label'])}, {m['cpu']}, {m['os']}. "
              f"Median of {r['config']['runs']} runs, size L.\n")
        all_impls = sorted({i for a in r["summary"].values() for i in a}, key=lambda i: (list(LANGS).index(i.split('-')[0]), "-" in i, i))
        print("| algorithm | " + " | ".join(all_impls) + " |\n|---|" + "---|" * len(all_impls))
        for a, d in r["summary"].items():
            vals = {i: d.get(i, {}).get("L", {}).get("median_ms") for i in all_impls}
            best = min(v for v in vals.values() if v is not None)
            cells = ["—" if v is None else f"{v:,.1f} ms" + ("" if v == best else f" ×{v / best:.1f}") for v in vals.values()]
            print(f"| {a} | " + " | ".join(cells) + " |")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fixtures")
    f.add_argument("algos", nargs="*")
    c = sub.add_parser("check")
    c.add_argument("algo")
    c.add_argument("impl")
    c.add_argument("--src", help="folder with the source (default: the reference solution)")
    c.add_argument("--hidden", type=int, help="also run hidden cases generated with this seed")
    c.add_argument("--timeout", type=int, default=120)
    b = sub.add_parser("bench")
    b.add_argument("--algo")
    b.add_argument("--impl")
    b.add_argument("--sizes", help="comma-separated size labels, default S,M,L")
    b.add_argument("--runs", type=int, default=20)
    b.add_argument("--warmup", type=int, default=10)
    b.add_argument("--seed", type=int, default=20261220)
    b.add_argument("--label", help="machine label in the run id, e.g. c4-standard-8")
    b.add_argument("--agent", action="store_true", help="also time the code the agent wrote (passing runs)")
    b.add_argument("--resume", metavar="DIR", help="continue an interrupted run from results/<run-id>.partial")
    e = sub.add_parser("export")
    e.add_argument("file")
    sub.add_parser("inflate-summary")
    s = sub.add_parser("summary")
    s.add_argument("run", nargs="?")
    args = ap.parse_args()
    if args.cmd == "fixtures":
        return fixtures(args)
    if args.cmd == "check":
        return check(args)
    if args.cmd == "bench":
        return bench(args)
    if args.cmd == "export":
        return export(args)
    if args.cmd == "inflate-summary":
        return inflate_summary(args)
    return summary_cmd(args)


if __name__ == "__main__":
    sys.exit(main() or 0)
