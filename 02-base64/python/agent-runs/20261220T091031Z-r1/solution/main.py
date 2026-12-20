"""Base64 decoding (RFC 4648, standard alphabet, no padding, no whitespace), written by hand."""
import sys
import time

# BEGIN ALGORITHM
_ALPHABET = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"


def _table(transform) -> bytes:
    """256-byte translate table mapping each alphabet character to transform(sextet)."""
    table = bytearray(256)
    for value, char in enumerate(_ALPHABET):
        table[char] = transform(value)
    return bytes(table)


# Each quad of sextets a b c d yields three bytes:
#   out0 = a << 2 | b >> 4,  out1 = (b & 0xF) << 4 | c >> 2,  out2 = (c & 3) << 6 | d
# Every term is produced directly from the input character by a translate table, and the
# two terms of each output byte occupy disjoint bits, so OR-ing them never carries.
_A_HI = _table(lambda v: (v << 2) & 0xFF)
_B_LO = _table(lambda v: v >> 4)
_B_HI = _table(lambda v: (v & 0x0F) << 4)
_C_LO = _table(lambda v: v >> 2)
_C_HI = _table(lambda v: (v & 0x03) << 6)
_D_LO = _table(lambda v: v)


def _or_bytes(x: bytes, y: bytes) -> bytes:
    """Bytewise OR of two equal-length byte strings with disjoint bits per byte."""
    return (int.from_bytes(x, "little") | int.from_bytes(y, "little")).to_bytes(len(x), "little")


def decode(text: bytes) -> bytes | None:
    """Decode Base64 (standard alphabet, no padding, no whitespace).
    Returns the decoded bytes, or None if the text is not valid in this format."""
    if len(text) % 4 or text.translate(None, _ALPHABET):
        return None

    a, b, c, d = text[0::4], text[1::4], text[2::4], text[3::4]
    out = bytearray(3 * len(a))
    out[0::3] = _or_bytes(a.translate(_A_HI), b.translate(_B_LO))
    out[1::3] = _or_bytes(b.translate(_B_HI), c.translate(_C_LO))
    out[2::3] = _or_bytes(c.translate(_C_HI), d.translate(_D_LO))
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
