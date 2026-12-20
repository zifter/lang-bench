"""Base64 decoding (RFC 4648, standard alphabet, no padding, no whitespace), written by hand."""
import sys
import time

# BEGIN ALGORITHM
ALPHABET = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
TABLE = [255] * 256
for value, char in enumerate(ALPHABET):
    TABLE[char] = value


def decode(text: bytes) -> bytes | None:
    """The decoded bytes, or None if the text is not valid Base64."""
    if len(text) % 4:
        return None
    out = bytearray(len(text) // 4 * 3)
    t = TABLE
    for i in range(0, len(text), 4):
        a, b, c, d = t[text[i]], t[text[i + 1]], t[text[i + 2]], t[text[i + 3]]
        if (a | b | c | d) > 63:
            return None
        o = i // 4 * 3
        out[o : o + 3] = (a << 18 | b << 12 | c << 6 | d).to_bytes(3, "big")
    return bytes(out)
# END ALGORITHM


def main() -> None:
    with open(sys.argv[1], "rb") as f:
        text = f.read()

    start = time.perf_counter_ns()
    out = decode(text)
    elapsed = time.perf_counter_ns() - start

    sys.stdout.buffer.write(out if out is not None else b"invalid input\n")
    print(f"time_ns={elapsed}", file=sys.stderr)


main()
