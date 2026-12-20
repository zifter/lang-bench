"""Base64 decoding (RFC 4648, standard alphabet, no padding, no whitespace), written by hand."""
import sys
import time

# BEGIN ALGORITHM
_ALPHABET = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"


def _make_table(transform) -> bytes:
    """A bytes.translate table mapping each alphabet byte to transform(its 6-bit value), truncated to 8 bits."""
    table = bytearray(256)
    for value, char in enumerate(_ALPHABET):
        table[char] = transform(value) & 0xFF
    return bytes(table)


# For a quad of 6-bit values (a, b, c, d) the three output bytes are
#   a << 2 | b >> 4,   b << 4 | c >> 2,   c << 6 | d
# Each half is produced by one translate table; the halves occupy disjoint bits.
_A_HI = _make_table(lambda v: v << 2)
_B_LO = _make_table(lambda v: v >> 4)
_B_HI = _make_table(lambda v: v << 4)
_C_LO = _make_table(lambda v: v >> 2)
_C_HI = _make_table(lambda v: v << 6)
_D_LO = _make_table(lambda v: v)

# Input bytes processed per step (a multiple of 4); keeps temporaries cache-resident.
_CHUNK = 1 << 16


def _merge(hi: bytes, lo: bytes) -> bytes:
    """Bitwise OR of two equal-length byte strings, done in C via big-int arithmetic."""
    return (int.from_bytes(hi, "little") | int.from_bytes(lo, "little")).to_bytes(len(hi), "little")


def decode(text: bytes) -> bytes | None:
    """Decode Base64 (standard alphabet, no padding, no whitespace).
    Returns the decoded bytes, or None if the text is not valid in this format."""
    if len(text) % 4 or text.translate(None, _ALPHABET):
        return None
    out = bytearray(len(text) // 4 * 3)
    pos = 0
    for start in range(0, len(text), _CHUNK):
        chunk = text[start:start + _CHUNK]
        a, b, c, d = chunk[0::4], chunk[1::4], chunk[2::4], chunk[3::4]
        stop = pos + len(a) * 3
        out[pos:stop:3] = _merge(a.translate(_A_HI), b.translate(_B_LO))
        out[pos + 1:stop:3] = _merge(b.translate(_B_HI), c.translate(_C_LO))
        out[pos + 2:stop:3] = _merge(c.translate(_C_HI), d.translate(_D_LO))
        pos = stop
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
