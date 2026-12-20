"""ChaCha20 (RFC 8439): encrypt a message. A benchmark, not production crypto: use a vetted library for that."""
import struct
import sys
import time

# BEGIN ALGORITHM
import array

_CONSTANTS = (0x61707865, 0x3320646E, 0x79622D32, 0x6B206574)
# Bulk evaluation: word i of many blocks is packed into one big integer, one 64-bit lane per block.
# Each 32-bit word sits in the low half of its lane, so additions and rotations never leak into
# neighbouring lanes once the result is masked.
_LANE_BYTES = 8
_CHUNK_BLOCKS = 4096      # blocks evaluated together per batch of big-integer arithmetic
_LITTLE_ENDIAN = sys.byteorder == "little"


def _rounds(x: list[int], mask: int) -> list[int]:
    """Run the 20 ChaCha20 rounds on 16 lane-packed state words."""
    x0, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15 = x
    for _ in range(10):
        # Column rounds.
        x0 = (x0 + x4) & mask; x12 ^= x0; x12 = ((x12 << 16) | (x12 >> 16)) & mask
        x8 = (x8 + x12) & mask; x4 ^= x8; x4 = ((x4 << 12) | (x4 >> 20)) & mask
        x0 = (x0 + x4) & mask; x12 ^= x0; x12 = ((x12 << 8) | (x12 >> 24)) & mask
        x8 = (x8 + x12) & mask; x4 ^= x8; x4 = ((x4 << 7) | (x4 >> 25)) & mask
        x1 = (x1 + x5) & mask; x13 ^= x1; x13 = ((x13 << 16) | (x13 >> 16)) & mask
        x9 = (x9 + x13) & mask; x5 ^= x9; x5 = ((x5 << 12) | (x5 >> 20)) & mask
        x1 = (x1 + x5) & mask; x13 ^= x1; x13 = ((x13 << 8) | (x13 >> 24)) & mask
        x9 = (x9 + x13) & mask; x5 ^= x9; x5 = ((x5 << 7) | (x5 >> 25)) & mask
        x2 = (x2 + x6) & mask; x14 ^= x2; x14 = ((x14 << 16) | (x14 >> 16)) & mask
        x10 = (x10 + x14) & mask; x6 ^= x10; x6 = ((x6 << 12) | (x6 >> 20)) & mask
        x2 = (x2 + x6) & mask; x14 ^= x2; x14 = ((x14 << 8) | (x14 >> 24)) & mask
        x10 = (x10 + x14) & mask; x6 ^= x10; x6 = ((x6 << 7) | (x6 >> 25)) & mask
        x3 = (x3 + x7) & mask; x15 ^= x3; x15 = ((x15 << 16) | (x15 >> 16)) & mask
        x11 = (x11 + x15) & mask; x7 ^= x11; x7 = ((x7 << 12) | (x7 >> 20)) & mask
        x3 = (x3 + x7) & mask; x15 ^= x3; x15 = ((x15 << 8) | (x15 >> 24)) & mask
        x11 = (x11 + x15) & mask; x7 ^= x11; x7 = ((x7 << 7) | (x7 >> 25)) & mask
        # Diagonal rounds.
        x0 = (x0 + x5) & mask; x15 ^= x0; x15 = ((x15 << 16) | (x15 >> 16)) & mask
        x10 = (x10 + x15) & mask; x5 ^= x10; x5 = ((x5 << 12) | (x5 >> 20)) & mask
        x0 = (x0 + x5) & mask; x15 ^= x0; x15 = ((x15 << 8) | (x15 >> 24)) & mask
        x10 = (x10 + x15) & mask; x5 ^= x10; x5 = ((x5 << 7) | (x5 >> 25)) & mask
        x1 = (x1 + x6) & mask; x12 ^= x1; x12 = ((x12 << 16) | (x12 >> 16)) & mask
        x11 = (x11 + x12) & mask; x6 ^= x11; x6 = ((x6 << 12) | (x6 >> 20)) & mask
        x1 = (x1 + x6) & mask; x12 ^= x1; x12 = ((x12 << 8) | (x12 >> 24)) & mask
        x11 = (x11 + x12) & mask; x6 ^= x11; x6 = ((x6 << 7) | (x6 >> 25)) & mask
        x2 = (x2 + x7) & mask; x13 ^= x2; x13 = ((x13 << 16) | (x13 >> 16)) & mask
        x8 = (x8 + x13) & mask; x7 ^= x8; x7 = ((x7 << 12) | (x7 >> 20)) & mask
        x2 = (x2 + x7) & mask; x13 ^= x2; x13 = ((x13 << 8) | (x13 >> 24)) & mask
        x8 = (x8 + x13) & mask; x7 ^= x8; x7 = ((x7 << 7) | (x7 >> 25)) & mask
        x3 = (x3 + x4) & mask; x14 ^= x3; x14 = ((x14 << 16) | (x14 >> 16)) & mask
        x9 = (x9 + x14) & mask; x4 ^= x9; x4 = ((x4 << 12) | (x4 >> 20)) & mask
        x3 = (x3 + x4) & mask; x14 ^= x3; x14 = ((x14 << 8) | (x14 >> 24)) & mask
        x9 = (x9 + x14) & mask; x4 ^= x9; x4 = ((x4 << 7) | (x4 >> 25)) & mask
    return [x0, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15]


def _keystream(key_words: tuple[int, ...], counter: int, nonce_words: tuple[int, ...], blocks: int) -> bytes:
    """Return the keystream of `blocks` consecutive blocks starting at block `counter`."""
    nbytes = blocks * _LANE_BYTES
    replicate = int.from_bytes((b"\x01" + bytes(_LANE_BYTES - 1)) * blocks, "little")
    mask = 0xFFFFFFFF * replicate
    counters = array.array("Q", [(counter + i) & 0xFFFFFFFF for i in range(blocks)])
    if not _LITTLE_ENDIAN:
        counters.byteswap()
    initial = [w * replicate for w in _CONSTANTS]
    initial += [w * replicate for w in key_words]
    initial.append(int.from_bytes(counters.tobytes(), "little"))
    initial += [w * replicate for w in nonce_words]

    mixed = _rounds(initial, mask)

    # Unpack: take the low 32-bit half of every lane and interleave the 16 words of each block.
    words = array.array("I", bytes(64 * blocks))
    low_half = 0 if _LITTLE_ENDIAN else 1
    for i, (a, b) in enumerate(zip(mixed, initial)):
        lanes = array.array("I", ((a + b) & mask).to_bytes(nbytes, "little"))
        words[i::16] = lanes[low_half::2]
    if not _LITTLE_ENDIAN:
        words.byteswap()
    return words.tobytes()


def xor_stream(key: bytes, counter: int, nonce: bytes, data: bytes) -> bytes:
    """Encrypt (or decrypt) data with ChaCha20 (RFC 8439, section 2.4): the keystream blocks for
    counter, counter + 1, ... XORed into the data. Returns the result."""
    if len(key) != 32 or len(nonce) != 12:
        raise ValueError("ChaCha20 needs a 32-byte key and a 12-byte nonce")
    key_words = struct.unpack("<8I", key)
    nonce_words = struct.unpack("<3I", nonce)
    out = bytearray()
    chunk_bytes = 64 * _CHUNK_BLOCKS
    for start in range(0, len(data), chunk_bytes):
        piece = data[start:start + chunk_bytes]
        n = len(piece)
        stream = _keystream(key_words, counter + start // 64, nonce_words, (n + 63) // 64)
        out += (int.from_bytes(piece, "little") ^ int.from_bytes(stream[:n], "little")).to_bytes(n, "little")
    return bytes(out)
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
