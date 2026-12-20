# 01. Sieve of Eratosthenes (simple)

Count the primes up to N and print the largest one.

Input: a text file with one integer N (2 <= N <= 10^9) and a newline.
Output: "<count> <largest>\n" — the number of primes p <= N and the largest such p.

## Sizes

| label | size |
|---|---|
| S | 1,000,000 |
| M | 10,000,000 |
| L | 100,000,000 |

## Files

- `tests/spec.py` — input generator (fixed seeds), the independent reference implementation, hidden cases
- `tests/public/` — public test inputs and expected outputs; `tests/SHA256SUMS` — hashes of every fixture
- `<lang>/solution/` — the hand-written reference solution
- `<lang>/stub/` — what the agent starts from; `<lang>/PROMPT.md` — the exact task given to the agent
- `<lang>/check.sh` — build and run the public tests; `<lang>/agent-runs/` — what the agent wrote, with transcripts
- `<lang>/variants/` — extra hand-written versions where they show something (see the root README)

Check one: `01-sieve/cpp/check.sh` or `python3 tools/harness.py check sieve cpp --hidden 7`.
