r"""Encrypt with the ChaCha20 stream cipher (RFC 8439, section 2.4). A benchmark, not production crypto.

Input: a binary file: a 32-byte key, a 12-byte nonce, a 4-byte initial block counter (little-endian), then
the plaintext (any length, possibly empty). Output: the ciphertext, exactly as many bytes as the plaintext.
Fixtures include the RFC 8439 test vectors (sections 2.4.2 and A.2)."""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
from fixtures import rand_bytes  # noqa: E402

SIZES = {"S": 1 << 20, "M": 8 << 20, "L": 32 << 20}  # bytes of plaintext
KEY = bytes(range(32))
NONCE = bytes.fromhex("000000090000004a00000000")
SUNSCREEN = (b"Ladies and Gentlemen of the class of '99: If I could offer you only one tip for the future, "
             b"sunscreen would be it.")
# RFC 8439 2.4.2: expected ciphertext of SUNSCREEN under KEY, nonce 000000000000004a00000000, counter 1
RFC_242 = bytes.fromhex(
    "6e2e359a2568f98041ba0728dd0d6981e97e7aec1d4360c20a27afccfd9fae0bf91b65c5524733ab8f593dabcd62b357"
    "1639d624e65152ab8f530c359f0861d807ca0dbf500d6a6156a38e088a22b65e52bc514d16ccf806818ce91ab7793736"
    "5af90bbf74a35be6b40b8eedf2785e42874d")
# RFC 8439 A.2 test vector #1: all-zero key, nonce and plaintext (64 bytes), counter 0
RFC_A2_1 = bytes.fromhex(
    "76b8e0ada0f13d90405d6ae55386bd28bdd219b8a08ded1aa836efcc8b770dc7da41597c5157488d7724e03fb8d84a37"
    "6a43b8f41518a11cc387b669b2ee6586")


def pack(key, nonce, counter, plaintext):
    return key + nonce + struct.pack("<I", counter) + plaintext


def bench_input(size):
    return pack(KEY, NONCE, 1, rand_bytes(6, size))


def public_cases():
    return {
        "rfc8439-2.4.2": pack(KEY, bytes.fromhex("000000000000004a00000000"), 1, SUNSCREEN),
        "rfc8439-a2-1": pack(bytes(32), bytes(12), 0, bytes(64)),
        "empty": pack(KEY, NONCE, 1, b""),
        "one-byte": pack(KEY, NONCE, 1, b"x"),
        "block-plus-one": pack(KEY, NONCE, 7, rand_bytes(7, 65)),
        "random-10k": pack(rand_bytes(8, 32), rand_bytes(9, 12), 42, rand_bytes(10, 10_000)),
    }


def hidden_cases(seed):
    import random
    r = random.Random(seed)
    return {f"random{i}": pack(rand_bytes(seed + i, 32), rand_bytes(seed + 10 + i, 12), r.randrange(1 << 20),
                               rand_bytes(seed + 20 + i, r.randint(0, 300_000))) for i in range(4)}


def _quarter(s, a, b, c, d):
    M = 0xFFFFFFFF
    s[a] = (s[a] + s[b]) & M; s[d] ^= s[a]; s[d] = ((s[d] << 16) | (s[d] >> 16)) & M
    s[c] = (s[c] + s[d]) & M; s[b] ^= s[c]; s[b] = ((s[b] << 12) | (s[b] >> 20)) & M
    s[a] = (s[a] + s[b]) & M; s[d] ^= s[a]; s[d] = ((s[d] << 8) | (s[d] >> 24)) & M
    s[c] = (s[c] + s[d]) & M; s[b] ^= s[c]; s[b] = ((s[b] << 7) | (s[b] >> 25)) & M


def _python_chacha(key, nonce, counter, data):
    out = bytearray()
    for blk in range(0, len(data), 64):
        init = [0x61707865, 0x3320646E, 0x79622D32, 0x6B206574, *struct.unpack("<8I", key),
                (counter + blk // 64) & 0xFFFFFFFF, *struct.unpack("<3I", nonce)]
        s = init[:]
        for _ in range(10):
            for q in ((0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15),
                      (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14)):
                _quarter(s, *q)
        ks = struct.pack("<16I", *((x + y) & 0xFFFFFFFF for x, y in zip(s, init)))
        out += bytes(x ^ y for x, y in zip(data[blk:blk + 64], ks))
    return bytes(out)


def reference(inp: bytes) -> bytes:
    key, nonce, counter, data = inp[:32], inp[32:44], struct.unpack("<I", inp[44:48])[0], inp[48:]
    try:  # the cryptography library (OpenSSL) when available: 16-byte nonce = counter || nonce
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms
        if counter + (len(data) + 63) // 64 > 1 << 32:
            raise ImportError  # OpenSSL carries the counter into the nonce; RFC 8439 does not define that case
        enc = Cipher(algorithms.ChaCha20(key, struct.pack("<I", counter) + nonce), mode=None).encryptor()
        return enc.update(data) + enc.finalize()
    except ImportError:
        return _python_chacha(key, nonce, counter, data)
