#!/usr/bin/env python3
"""Reads Claude Code's stream-json on stdin and writes each event with the time it arrived: {"t": unix_s, "e": event}."""
import json
import sys
import time

for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    try:
        e = json.loads(line)
    except ValueError:
        e = {"type": "raw", "text": line}
    sys.stdout.write(json.dumps({"t": round(time.time(), 3), "e": e}) + "\n")
    sys.stdout.flush()
