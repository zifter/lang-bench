# 06. ChaCha20 (hard)

Encrypt with the ChaCha20 stream cipher (RFC 8439, section 2.4). A benchmark, not production crypto.

Input: a binary file: a 32-byte key, a 12-byte nonce, a 4-byte initial block counter (little-endian), then
the plaintext (any length, possibly empty). Output: the ciphertext, exactly as many bytes as the plaintext.
Fixtures include the RFC 8439 test vectors (sections 2.4.2 and A.2).

## Sizes

| label | size |
|---|---|
| S | 1,048,576 |
| M | 8,388,608 |
| L | 33,554,432 |

## Files

- `tests/spec.py` — input generator (fixed seeds), the independent reference implementation, hidden cases
- `tests/public/` — public test inputs and expected outputs; `tests/SHA256SUMS` — hashes of every fixture
- `<lang>/solution/` — the hand-written reference solution
- `<lang>/stub/` — what the agent starts from; `<lang>/PROMPT.md` — the exact task given to the agent
- `<lang>/check.sh` — build and run the public tests; `<lang>/agent-runs/` — what the agent wrote, with transcripts
- `<lang>/variants/` — extra hand-written versions where they show something (see the root README)

Check one: `06-chacha20/cpp/check.sh` or `python3 tools/harness.py check chacha20 cpp --hidden 7`.
