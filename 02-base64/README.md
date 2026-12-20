# 02. Base64 decoding (medium)

Decode Base64 (RFC 4648 section 4, standard alphabet A-Z a-z 0-9 + /).

Input: a file of Base64 text. The format is restricted: no padding (the length is a multiple of 4),
no line breaks, no whitespace. Output: the decoded bytes, exactly. If the input is not valid in this
restricted format (length not a multiple of 4, or any byte outside the alphabet), the output is the
line "invalid input\n" instead.

## Sizes

| label | size |
|---|---|
| S | 1,048,576 |
| M | 16,777,216 |
| L | 67,108,864 |

## Files

- `tests/spec.py` — input generator (fixed seeds), the independent reference implementation, hidden cases
- `tests/public/` — public test inputs and expected outputs; `tests/SHA256SUMS` — hashes of every fixture
- `<lang>/solution/` — the hand-written reference solution
- `<lang>/stub/` — what the agent starts from; `<lang>/PROMPT.md` — the exact task given to the agent
- `<lang>/check.sh` — build and run the public tests; `<lang>/agent-runs/` — what the agent wrote, with transcripts
- `<lang>/variants/` — extra hand-written versions where they show something (see the root README)

Check one: `02-base64/cpp/check.sh` or `python3 tools/harness.py check base64 cpp --hidden 7`.
