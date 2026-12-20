"""ChaCha20 (RFC 8439): encrypt a message. A benchmark, not production crypto: use a vetted library for that."""
import struct
import sys
import time

# BEGIN ALGORITHM
from functools import lru_cache

# The keystream is computed for many blocks at once ("SIMD within a register"): each of the 16 state
# words is one big int holding a 64-bit lane per block, the 32-bit word in the low half of the lane and
# the high half as headroom for carries and rotations, masked off after every add/rotate. A handful of
# big-int operations per quarter round then cover a whole chunk of blocks.
_CONSTANTS = (0x61707865, 0x3320646E, 0x79622D32, 0x6B206574)
_CHUNK_BLOCKS = 1024  # blocks per batch: amortises interpreter overhead while staying cache-friendly


@lru_cache(maxsize=4)
def _lane_constants(lanes: int) -> tuple[int, int, int]:
    """(ones, mask, iota): every lane holding 1, 0xFFFFFFFF and its own index respectively."""
    ones = int.from_bytes(b"\x01\0\0\0\0\0\0\0" * lanes, "little")
    mask = ones * 0xFFFFFFFF
    iota = int.from_bytes(b"".join(i.to_bytes(8, "little") for i in range(lanes)), "little")
    return ones, mask, iota


def _keystream(words: tuple[int, ...], counter: int, lanes: int) -> bytes:
    """Keystream for `lanes` blocks with counters counter, counter + 1, ... (mod 2**32)."""
    ones, m, iota = _lane_constants(lanes)
    init = [w * ones for w in words]
    init[12] = ((counter & 0xFFFFFFFF) * ones + iota) & m
    x0, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15 = init

    for _ in range(10):
        # Column rounds.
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

        # Diagonal rounds.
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

    final = (x0, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15)
    out = [(x + s) & m for x, s in zip(final, init)]

    # Pair words 2k and 2k+1 into one 64-bit lane: little-endian, so each lane's bytes are exactly the
    # 8 keystream bytes at offset 8k of its block. Then interleave the 8 pairs block by block.
    stream = bytearray(64 * lanes)
    with memoryview(stream) as raw, raw.cast("Q") as view:
        for k in range(8):
            pair = out[2 * k] | (out[2 * k + 1] << 32)
            with memoryview(pair.to_bytes(8 * lanes, "little")) as src, src.cast("Q") as lanes_q:
                view[k::8] = lanes_q
    return stream


def xor_stream(key: bytes, counter: int, nonce: bytes, data: bytes) -> bytes:
    """Encrypt (or decrypt) data with ChaCha20 (RFC 8439, section 2.4): the keystream blocks for
    counter, counter + 1, ... XORed into the data. Returns the result."""
    if len(key) != 32 or len(nonce) != 12:
        raise ValueError("ChaCha20 needs a 32-byte key and a 12-byte nonce")
    words = (*_CONSTANTS, *struct.unpack("<8I", key), 0, *struct.unpack("<3I", nonce))

    chunk = 64 * _CHUNK_BLOCKS
    parts = []
    for offset in range(0, len(data), chunk):
        piece = data[offset:offset + chunk]
        stream = _keystream(words, counter + offset // 64, -(-len(piece) // 64))
        mixed = int.from_bytes(piece, "little") ^ int.from_bytes(stream[:len(piece)], "little")
        parts.append(mixed.to_bytes(len(piece), "little"))
    return b"".join(parts)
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
