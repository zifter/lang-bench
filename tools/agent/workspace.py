#!/usr/bin/env python3
"""Assembles a fresh task folder for one agent run: PROMPT.md, solution/ (a copy of the stub), the public tests,
check.sh and the public checker; for Rattle and Blood also the language docs. Nothing else from the repository.

    python3 tools/agent/workspace.py ALGO LANG DEST
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import harness  # noqa: E402

CHECK_SH = """#!/bin/sh
# Builds solution/ and runs the public tests in tests/. The judge reruns hidden tests afterwards.
cd "$(dirname "$0")" && exec "${PYTHON_HARNESS:-python3}" tools/public_check.py
"""
# Rattle's documentation that goes into the task folder (the model may not know the language)
RATTLE_DOCS = {"rattle/docs/GUIDE.md": "GUIDE.md", "rattle/docs/REFERENCE.md": "REFERENCE.md",
               "skills/rattle/SKILL.md": "SKILL.md", "skills/rattle/references": "skill-references",
               "skills/antt/SKILL.md": "ANTT-SKILL.md", "antt/docs/primer.md": "ANTT-PRIMER.md"}
# The same for Blood, from the checkout at the pinned commit: the agent skill it ships, its references and examples,
# and the guide
BLOOD_DOCS = {"skills/blood/SKILL.md": "SKILL.md", "skills/blood/references": "references",
              "skills/blood/examples": "examples", "docs/guide": "guide"}


def copy_docs(checkout, docs, dest):
    dest.mkdir()
    for src, name in docs.items():
        p = Path(checkout) / src
        (shutil.copytree if p.is_dir() else shutil.copy2)(p, dest / name)


def build(algo, lang, dest, rattle_home=None, blood_dir=None):
    d = harness.algo_dir(algo)
    dest = Path(dest)
    if dest.exists():
        sys.exit(f"{dest} exists")
    (dest / "tests").mkdir(parents=True)
    (dest / "tools").mkdir()
    for f in (d / "tests" / "public").iterdir():
        shutil.copy2(f, dest / "tests" / f.name)
    shutil.copytree(d / lang / "stub", dest / "solution")
    shutil.copy2(d / lang / "PROMPT.md", dest / "PROMPT.md")
    (dest / "check.sh").write_text(CHECK_SH)
    (dest / "check.sh").chmod(0o755)
    shutil.copy2(ROOT / "tools" / "agent" / "public_check.py", dest / "tools" / "public_check.py")
    shutil.copy2(ROOT / "tools" / "cxx", dest / "tools" / "cxx")
    cfg = dict(harness.LANGS[lang])
    if lang == "rattle":
        shutil.copy2(ROOT / "tools" / "rattle-build.sh", dest / "tools" / "rattle-build.sh")
        copy_docs(rattle_home, RATTLE_DOCS, dest / "docs")
    if lang == "blood":
        shutil.copy2(ROOT / "tools" / "blood-build.sh", dest / "tools" / "blood-build.sh")
        copy_docs(Path(blood_dir) / "src", BLOOD_DOCS, dest / "docs")
    (dest / "tools" / "task.json").write_text(json.dumps({
        "algo": d.name, "lang": lang, "lang_config": cfg, "isa": harness.isa_flags(),
        "compare": "float" if d.name.endswith("nbody") else "exact"}, indent=1))
    return dest


if __name__ == "__main__":
    import os
    build(sys.argv[1], sys.argv[2], sys.argv[3], os.environ.get("RATTLE_HOME"), os.environ.get("LANG_BENCH_BLOOD"))
