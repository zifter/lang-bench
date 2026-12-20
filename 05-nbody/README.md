# 05. N-body simulation (hard)

Simulate the four Jovian planets around the Sun (the Benchmarks Game task).

Input: a text file with one integer n, the number of steps (0 <= n). Use the Benchmarks Game initial
conditions (positions in AU, velocities in AU/day times 365.24, masses in solar masses times 4*pi^2),
offset the Sun's momentum, then print the total energy with 9 decimals, advance n steps of dt = 0.01, and
print the energy again. Output: two lines, "%.9f". The judge compares numerically with tolerance 1e-8,
since rounding differs between compilers.

## Sizes

| label | size |
|---|---|
| S | 100,000 |
| M | 1,000,000 |
| L | 5,000,000 |

## Files

- `tests/spec.py` — input generator (fixed seeds), the independent reference implementation, hidden cases
- `tests/public/` — public test inputs and expected outputs; `tests/SHA256SUMS` — hashes of every fixture
- `<lang>/solution/` — the hand-written reference solution
- `<lang>/stub/` — what the agent starts from; `<lang>/PROMPT.md` — the exact task given to the agent
- `<lang>/check.sh` — build and run the public tests; `<lang>/agent-runs/` — what the agent wrote, with transcripts
- `<lang>/variants/` — extra hand-written versions where they show something (see the root README)

Check one: `05-nbody/cpp/check.sh` or `python3 tools/harness.py check nbody cpp --hidden 7`.
