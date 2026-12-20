"""Base64 decoding (RFC 4648, standard alphabet, no padding, no whitespace), written by hand."""
import sys
import time

# BEGIN ALGORITHM
_ALPHABET = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"

# Maps each alphabet byte to its 6-bit value. Other bytes are rejected before translation.
_SEXTETS = bytearray(256)
for _value, _char in enumerate(_ALPHABET):
    _SEXTETS[_char] = _value
_SEXTETS = bytes(_SEXTETS)

# The packing works on big integers; chunking keeps them cache-sized.
_CHUNK = 1 << 15  # input bytes per chunk; must be a multiple of 4


def _lane_masks(size: int) -> tuple[int, int, int, int]:
    """Bit masks spanning `size` bytes, repeating per big-endian 32-bit lane [a, b, c, d]."""
    lanes = size // 4
    return (
        int.from_bytes(b"\x0f\xc0\x0f\xc0" * lanes),  # a and c, after shifting right by 2
        int.from_bytes(b"\x00\x3f\x00\x3f" * lanes),  # b and d, in place
        int.from_bytes(b"\x00\xff\xf0\x00" * lanes),  # a<<6|b, after shifting right by 4
        int.from_bytes(b"\x00\x00\x0f\xff" * lanes),  # c<<6|d, in place
    )


_FULL_CHUNK_MASKS = _lane_masks(_CHUNK)


def _pack(sextets: bytes, masks: tuple[int, int, int, int]) -> bytearray:
    """Pack each group of four 6-bit values (one per byte) into three bytes."""
    shifted_ac, bd, shifted_ab, cd = masks
    x = int.from_bytes(sextets)
    # Lane a<<24 | b<<16 | c<<8 | d  ->  (a<<6 | b)<<16 | (c<<6 | d)
    x = ((x >> 2) & shifted_ac) | (x & bd)
    # Lane p<<16 | q  ->  p<<12 | q, i.e. the 24 decoded bits under a zero top byte
    x = ((x >> 4) & shifted_ab) | (x & cd)
    out = bytearray(x.to_bytes(len(sextets)))
    del out[::4]  # drop the zero top byte of every lane
    return out


def decode(text: bytes) -> bytes | None:
    """Decode Base64 (standard alphabet, no padding, no whitespace).
    Returns the decoded bytes, or None if the text is not valid in this format."""
    size = len(text)
    if size % 4 or text.translate(None, _ALPHABET):
        return None
    sextets = text.translate(_SEXTETS)
    out = bytearray()
    full = size - size % _CHUNK
    for start in range(0, full, _CHUNK):
        out += _pack(sextets[start:start + _CHUNK], _FULL_CHUNK_MASKS)
    if full < size:
        out += _pack(sextets[full:], _lane_masks(size - full))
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
