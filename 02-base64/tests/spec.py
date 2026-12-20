r"""Decode Base64 (RFC 4648 section 4, standard alphabet A-Z a-z 0-9 + /).

Input: a file of Base64 text. The format is restricted: no padding (the length is a multiple of 4),
no line breaks, no whitespace. Output: the decoded bytes, exactly. If the input is not valid in this
restricted format (length not a multiple of 4, or any byte outside the alphabet), the output is the
line "invalid input\n" instead."""
import base64
import binascii
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
from fixtures import rand_bytes  # noqa: E402

SIZES = {"S": 1 << 20, "M": 16 << 20, "L": 64 << 20}  # bytes of Base64 text
INVALID = b"invalid input\n"


def text(seed, n):
    """n characters of valid Base64 (n a multiple of 4): the encoding of 3n/4 random bytes."""
    return base64.b64encode(rand_bytes(seed, n // 4 * 3))


def bench_input(size):
    return text(1, size)


def public_cases():
    return {
        "empty": b"",
        "one-quad": b"TWFu",
        "rfc4648": b"Zm9vYmFy",
        "all-alphabet": base64.b64encode(bytes(range(256)) + b"\0\0"),
        "random-4k": text(2, 4096),
        "bad-length": b"TWFuTW",
        "bad-char": b"TW-u",
        "padding": b"TWE=",
        "newline": b"TWFu\nTWFu",
        "high-byte": b"TWF\xff",
    }


def hidden_cases(seed):
    import random
    r = random.Random(seed)
    cases = {f"random{i}": text(seed + i, 4 * r.randint(0, 50_000)) for i in range(4)}
    good = bytearray(text(seed + 9, 400))
    good[r.randrange(len(good))] = r.choice(b"=-_ .\n\x00\x80")
    cases["one-bad-byte"] = bytes(good)
    return cases


def reference(inp: bytes) -> bytes:
    if len(inp) % 4:
        return INVALID
    alphabet = set(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/")
    if any(b not in alphabet for b in inp[:1 << 16]) or not set(inp) <= alphabet:
        return INVALID
    try:
        return binascii.a2b_base64(inp, strict_mode=True)
    except binascii.Error:
        return INVALID
