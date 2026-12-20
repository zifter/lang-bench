# 03. Binary trees (medium)

Allocate, walk and free many perfect binary trees (the Benchmarks Game task).

Input: a text file with one integer n (0 <= n <= 24). Let min_depth = 4, max_depth = max(min_depth + 2, n).
1. Build a tree of depth max_depth + 1, count its nodes, print "stretch tree of depth D\t check: C", free it.
2. Build a long-lived tree of depth max_depth and keep it.
3. For depth = min_depth, min_depth + 2, ..., max_depth: build, count and free 2^(max_depth - depth + min_depth)
   trees of that depth; print "N\t trees of depth D\t check: SUM" with the summed node counts.
4. Print "long lived tree of depth D\t check: C" for the long-lived tree.
A tree of depth 0 is one node; a tree of depth d is a node with two subtrees of depth d - 1. Every tree must
really be allocated and walked: closed-form answers are not allowed (the judge reviews the code).

## Sizes

| label | size |
|---|---|
| S | 14 |
| M | 17 |
| L | 20 |

## Files

- `tests/spec.py` — input generator (fixed seeds), the independent reference implementation, hidden cases
- `tests/public/` — public test inputs and expected outputs; `tests/SHA256SUMS` — hashes of every fixture
- `<lang>/solution/` — the hand-written reference solution
- `<lang>/stub/` — what the agent starts from; `<lang>/PROMPT.md` — the exact task given to the agent
- `<lang>/check.sh` — build and run the public tests; `<lang>/agent-runs/` — what the agent wrote, with transcripts
- `<lang>/variants/` — extra hand-written versions where they show something (see the root README)

Check one: `03-binary-trees/cpp/check.sh` or `python3 tools/harness.py check binary-trees cpp --hidden 7`.
