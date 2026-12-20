#!/usr/bin/env python3
"""The checker inside an agent's task folder: build solution/ and run the public tests in tests/.
It has no reference implementation and no hidden tests; the judge runs those afterwards from a pristine copy."""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent   # the task folder
TASK = json.loads((HERE / "tools" / "task.json").read_text())
LANG = TASK["lang"]
CFG = TASK["lang_config"]


def expand(cmd, **kw):
    out = []
    for part in cmd:
        if part in ("{isa_c}", "{isa_rust}"):
            out += TASK["isa"][part[5:-1]]
        else:
            out.append(part.format(**kw))
    return out


def main():
    src = HERE / "solution"
    tmp = Path(tempfile.mkdtemp(prefix="check-"))
    kw = dict(src=src, srcfile=src / CFG["source"], out=tmp / "main", outdir=tmp, root=HERE, python=os.environ.get("PYTHON", "python3"))
    env = {**os.environ, **TASK["isa"]["env"]}
    if CFG.get("build"):
        t = time.perf_counter()
        r = subprocess.run(expand(CFG["build"], **kw), capture_output=True, text=True, env=env)
        print(f"build: {time.perf_counter() - t:.1f} s")
        if r.returncode:
            print((r.stdout + r.stderr)[-6000:])
            print("RESULT: build failed")
            return 2
    run = expand(CFG["run"], **kw)
    failed = total = 0
    for inp in sorted((HERE / "tests").glob("*.in")):
        total += 1
        try:
            p = subprocess.run([*run, str(inp)], capture_output=True, timeout=60, env=env)
            got, err = p.stdout, p.stderr.decode(errors="replace")
            want = inp.with_suffix(".out").read_bytes()
            if p.returncode:
                ok, why = False, f"exit {p.returncode}: {err.strip()[-400:]}"
            elif not re.search(r"time_ns=\d+", err):
                ok, why = False, "no time_ns=<n> on stderr"
            elif TASK["compare"] == "float":
                try:
                    a, b = want.decode().split(), got.decode().split()
                    ok = len(a) == len(b) and all(abs(float(x) - float(y)) <= 1e-8 for x, y in zip(a, b)) and got.endswith(b"\n")
                except ValueError:
                    ok = False
                why = "ok" if ok else f"expected {want[:200]!r}, got {got[:200]!r}"
            else:
                ok = got == want
                why = "ok" if ok else f"expected {len(want)} bytes {want[:120]!r}, got {len(got)} bytes {got[:120]!r}"
        except subprocess.TimeoutExpired:
            ok, why = False, "timeout after 60 s"
        failed += not ok
        print(f"  {inp.stem:24} {why}")
    print(f"RESULT: {total - failed}/{total} passed" + ("" if failed else " — all tests pass"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
