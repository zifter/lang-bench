# 07. Inflate (DEFLATE decompression) (hard)

Decompress a raw DEFLATE stream (RFC 1951): stored, fixed-Huffman and dynamic-Huffman blocks.

Input: a file holding one raw DEFLATE stream (no zlib or gzip wrapper). Output: the decompressed bytes, exactly.
The stream ends with the final block; padding bits and any bytes after it are ignored. If the stream is malformed,
the output is the line "invalid input\n" instead, and the program must not crash. Malformed means any of: block
type 3, a stored block whose LEN and NLEN don't match, a stream that ends before its final block does, an
over-subscribed set of code lengths, a code-length repeat with nothing to repeat or that runs past the end, a
literal/length symbol 286 or 287 or a distance symbol 30 or 31, or a distance farther back than the output so far.
(Incomplete Huffman codes are not tested: decoders differ on them.)

The benchmark inputs are files of the Canterbury and Silesia corpora (downloads pinned by SHA-256), compressed at
level 6 by the zlib inside the pinned CPython; every fixture's hash is in tests/SHA256SUMS.

## Sizes

| label | size |
|---|---|
| S | cantrbry/alice29.txt |
| M | silesia/dickens |
| L | silesia/mozilla |

## Files

- `tests/spec.py` — input generator (fixed seeds), the independent reference implementation, hidden cases
- `tests/public/` — public test inputs and expected outputs; `tests/SHA256SUMS` — hashes of every fixture
- `<lang>/solution/` — the hand-written reference solution
- `<lang>/stub/` — what the agent starts from; `<lang>/PROMPT.md` — the exact task given to the agent
- `<lang>/check.sh` — build and run the public tests; `<lang>/agent-runs/` — what the agent wrote, with transcripts
- `<lang>/variants/` — extra hand-written versions where they show something (see the root README)

Check one: `07-inflate/cpp/check.sh` or `python3 tools/harness.py check inflate cpp --hidden 7`.
