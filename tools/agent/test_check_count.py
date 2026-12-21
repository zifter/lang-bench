#!/usr/bin/env python3
"""Regression cases for counting ./check.sh executions in agent shell commands (tools/agent/judge.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.judge import check_invocations  # noqa: E402

CASES = {
    "./check.sh": 1,
    "./check.sh 2>&1 | tail -30": 1,
    "date; ./check.sh; date": 1,
    "cd x && ./check.sh": 1,
    "time ./check.sh": 1,
    "bash check.sh": 1,
    "./check.sh && ./check.sh": 2,
    "cat check.sh": 0,
    "cat ./check.sh && ls -la": 0,
    "grep foo check.sh": 0,
    "echo ./check.sh": 0,
    "echo 'x; ./check.sh ; y'": 0,
    'echo "run ./check.sh next"': 0,
    "false && ./check.sh": 1,  # inferred from the text: a list that short-circuits still counts
}
bad = {cmd: (check_invocations(cmd), want) for cmd, want in CASES.items() if check_invocations(cmd) != want}
if bad:
    sys.exit(f"wrong counts (got, want): {bad}")
print(f"ok   {len(CASES)} check.sh counting cases")
