"""ChaCha20 (RFC 8439): encrypt a message. A benchmark, not production crypto: use a vetted library for that."""
import struct
import sys
import time

# BEGIN ALGORITHM
MASK = 0xFFFFFFFF
CONSTANTS = (0x61707865, 0x3320646E, 0x79622D32, 0x6B206574)
ROUNDS = ((0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15),
          (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14))


def block(key_words: tuple, counter: int, nonce_words: tuple) -> bytes:
    """The 64-byte keystream block for one counter value (RFC 8439, section 2.3)."""
    init = [*CONSTANTS, *key_words, counter, *nonce_words]
    s = init[:]
    for _ in range(10):
        for a, b, c, d in ROUNDS:
            s[a] = (s[a] + s[b]) & MASK; x = s[d] ^ s[a]; s[d] = (x << 16 | x >> 16) & MASK
            s[c] = (s[c] + s[d]) & MASK; x = s[b] ^ s[c]; s[b] = (x << 12 | x >> 20) & MASK
            s[a] = (s[a] + s[b]) & MASK; x = s[d] ^ s[a]; s[d] = (x << 8 | x >> 24) & MASK
            s[c] = (s[c] + s[d]) & MASK; x = s[b] ^ s[c]; s[b] = (x << 7 | x >> 25) & MASK
    return struct.pack("<16I", *((x + y) & MASK for x, y in zip(s, init)))


def xor_stream(key: bytes, counter: int, nonce: bytes, data: bytes) -> bytes:
    """Encrypts (or decrypts) data (RFC 8439, section 2.4)."""
    key_words, nonce_words = struct.unpack("<8I", key), struct.unpack("<3I", nonce)
    out = bytearray()
    for offset in range(0, len(data), 64):
        chunk = data[offset : offset + 64]
        ks = block(key_words, (counter + offset // 64) & MASK, nonce_words)[: len(chunk)]
        # XOR up to 64 bytes at once as two big integers instead of byte by byte
        out += (int.from_bytes(chunk, "little") ^ int.from_bytes(ks, "little")).to_bytes(len(chunk), "little")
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
