"""ChaCha20 (RFC 8439): encrypt a message. A benchmark, not production crypto: use a vetted library for that."""
import struct
import sys
import time

# BEGIN ALGORITHM
# Many blocks are computed at once, SWAR style, on Python's arbitrary-precision integers: each of the 16 state
# words is one big int holding that word for every block in a batch, one block per 64-bit lane. A lane keeps its
# 32-bit value in the low half; the high half absorbs carries and rotated-out bits, which a mask then clears.
# Every operation of the cipher thus runs over a whole batch in a single C-level big-int operation.

_BLOCK = 64
_BATCH_BLOCKS = 1024  # 64 KiB of keystream per batch: big enough to amortize overhead, small enough for cache
_SIGMA = struct.unpack("<4I", b"expand 32-byte k")


class _Lanes:
    """Per-batch-size constants: the lane mask, a 1 in every lane, and the lane indices 0, 1, 2, ..."""

    __slots__ = ("count", "mask", "ones", "iota")

    def __init__(self, count: int) -> None:
        self.count = count
        self.mask = int.from_bytes(b"\xff\xff\xff\xff\0\0\0\0" * count, "little")
        self.ones = int.from_bytes(b"\x01\0\0\0\0\0\0\0" * count, "little")
        self.iota = int.from_bytes(struct.pack(f"<{count}Q", *range(count)), "little")


def _keystream(lanes: _Lanes, words: tuple[int, ...], counter: int) -> bytearray:
    """The keystream for lanes.count consecutive blocks starting at counter, as bytes."""
    m, ones = lanes.mask, lanes.ones
    init = [w * ones for w in words]
    init[12] = (counter * ones + lanes.iota) & m  # the block counter wraps modulo 2**32
    x0, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15 = init

    for _ in range(10):
        # Column rounds: (0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15).
        x0 = (x0 + x4) & m; x12 ^= x0; x12 = ((x12 << 16) | (x12 >> 16)) & m
        x8 = (x8 + x12) & m; x4 ^= x8; x4 = ((x4 << 12) | (x4 >> 20)) & m
        x0 = (x0 + x4) & m; x12 ^= x0; x12 = ((x12 << 8) | (x12 >> 24)) & m
        x8 = (x8 + x12) & m; x4 ^= x8; x4 = ((x4 << 7) | (x4 >> 25)) & m

        x1 = (x1 + x5) & m; x13 ^= x1; x13 = ((x13 << 16) | (x13 >> 16)) & m
        x9 = (x9 + x13) & m; x5 ^= x9; x5 = ((x5 << 12) | (x5 >> 20)) & m
        x1 = (x1 + x5) & m; x13 ^= x1; x13 = ((x13 << 8) | (x13 >> 24)) & m
        x9 = (x9 + x13) & m; x5 ^= x9; x5 = ((x5 << 7) | (x5 >> 25)) & m

        x2 = (x2 + x6) & m; x14 ^= x2; x14 = ((x14 << 16) | (x14 >> 16)) & m
        x10 = (x10 + x14) & m; x6 ^= x10; x6 = ((x6 << 12) | (x6 >> 20)) & m
        x2 = (x2 + x6) & m; x14 ^= x2; x14 = ((x14 << 8) | (x14 >> 24)) & m
        x10 = (x10 + x14) & m; x6 ^= x10; x6 = ((x6 << 7) | (x6 >> 25)) & m

        x3 = (x3 + x7) & m; x15 ^= x3; x15 = ((x15 << 16) | (x15 >> 16)) & m
        x11 = (x11 + x15) & m; x7 ^= x11; x7 = ((x7 << 12) | (x7 >> 20)) & m
        x3 = (x3 + x7) & m; x15 ^= x3; x15 = ((x15 << 8) | (x15 >> 24)) & m
        x11 = (x11 + x15) & m; x7 ^= x11; x7 = ((x7 << 7) | (x7 >> 25)) & m

        # Diagonal rounds: (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14).
        x0 = (x0 + x5) & m; x15 ^= x0; x15 = ((x15 << 16) | (x15 >> 16)) & m
        x10 = (x10 + x15) & m; x5 ^= x10; x5 = ((x5 << 12) | (x5 >> 20)) & m
        x0 = (x0 + x5) & m; x15 ^= x0; x15 = ((x15 << 8) | (x15 >> 24)) & m
        x10 = (x10 + x15) & m; x5 ^= x10; x5 = ((x5 << 7) | (x5 >> 25)) & m

        x1 = (x1 + x6) & m; x12 ^= x1; x12 = ((x12 << 16) | (x12 >> 16)) & m
        x11 = (x11 + x12) & m; x6 ^= x11; x6 = ((x6 << 12) | (x6 >> 20)) & m
        x1 = (x1 + x6) & m; x12 ^= x1; x12 = ((x12 << 8) | (x12 >> 24)) & m
        x11 = (x11 + x12) & m; x6 ^= x11; x6 = ((x6 << 7) | (x6 >> 25)) & m

        x2 = (x2 + x7) & m; x13 ^= x2; x13 = ((x13 << 16) | (x13 >> 16)) & m
        x8 = (x8 + x13) & m; x7 ^= x8; x7 = ((x7 << 12) | (x7 >> 20)) & m
        x2 = (x2 + x7) & m; x13 ^= x2; x13 = ((x13 << 8) | (x13 >> 24)) & m
        x8 = (x8 + x13) & m; x7 ^= x8; x7 = ((x7 << 7) | (x7 >> 25)) & m

        x3 = (x3 + x4) & m; x14 ^= x3; x14 = ((x14 << 16) | (x14 >> 16)) & m
        x9 = (x9 + x14) & m; x4 ^= x9; x4 = ((x4 << 12) | (x4 >> 20)) & m
        x3 = (x3 + x4) & m; x14 ^= x3; x14 = ((x14 << 8) | (x14 >> 24)) & m
        x9 = (x9 + x14) & m; x4 ^= x9; x4 = ((x4 << 7) | (x4 >> 25)) & m

    # Add the initial state, then serialize: lane b of word j becomes bytes 64*b + 4*j .. 64*b + 4*j + 3.
    width = 8 * lanes.count
    out = bytearray(_BLOCK * lanes.count)
    final = (x0, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15)
    for j, (x, x_init) in enumerate(zip(final, init)):
        word = ((x + x_init) & m).to_bytes(width, "little")
        for k in range(4):
            out[4 * j + k :: _BLOCK] = word[k::8]
    return out


def xor_stream(key: bytes, counter: int, nonce: bytes, data: bytes) -> bytes:
    """Encrypt (or decrypt) data with ChaCha20 (RFC 8439, section 2.4): the keystream blocks for
    counter, counter + 1, ... XORed into the data. Returns the result."""
    if not data:
        return b""
    words = (*_SIGMA, *struct.unpack("<8I", key), 0, *struct.unpack("<3I", nonce))
    n_blocks = -(-len(data) // _BLOCK)
    batch = min(n_blocks, _BATCH_BLOCKS)
    lanes = _Lanes(batch)

    parts = []
    for first in range(0, n_blocks, batch):
        if n_blocks - first < batch:
            lanes = _Lanes(n_blocks - first)
        parts.append(_keystream(lanes, words, counter + first))
    stream = b"".join(parts)

    n = len(data)
    result = int.from_bytes(data, "little") ^ int.from_bytes(stream[:n], "little")
    return result.to_bytes(n, "little")
# END ALGORITHM


def main() -> None:
    with open(sys.argv[1], "rb") as f:
        raw = f.read()
    key, nonce, counter, data = raw[:32], raw[32:44], struct.unpack("<I", raw[44:48])[0], raw[48:]

    start = time.perf_counter_ns()
    out = xor_stream(key, counter, nonce, data)
    elapsed = time.perf_counter_ns() - start

    sys.stdout.buffer.write(out)
    print(f"time_ns={elapsed}", file=sys.stderr)


main()
