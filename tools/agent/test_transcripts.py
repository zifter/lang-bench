#!/usr/bin/env python3
"""Fails if a published agent transcript or metrics file carries Claude Code service metadata (see strip.py)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from strip import FORBIDDEN  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from keys(v)


bad = []
files = sorted(ROOT.glob("0*/*/agent-runs/*/transcript.jsonl")) + sorted(ROOT.glob("0*/*/agent-runs/*/metrics.json"))
for f in files:
    lines = f.read_text().splitlines() if f.suffix == ".jsonl" else [f.read_text()]
    for n, line in enumerate(lines, 1):
        obj = json.loads(line)
        found = FORBIDDEN & set(keys(obj))
        if found:
            bad.append(f"{f.relative_to(ROOT)}:{n}: {sorted(found)}")
for f in sorted(ROOT.glob("0*/*/agent-runs/*")):
    for name in ("transcript.raw.jsonl", "network.txt"):
        if (f / name).exists():
            bad.append(f"{(f / name).relative_to(ROOT)}: raw file must not be published")
if bad:
    sys.exit("service metadata in published agent files:\n  " + "\n  ".join(bad[:50]))
print(f"ok   {len(files)} agent files without service metadata")
