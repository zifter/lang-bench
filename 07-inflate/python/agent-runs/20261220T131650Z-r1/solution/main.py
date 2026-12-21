"""Inflate: decompress a raw DEFLATE stream (RFC 1951), in pure Python."""
import sys
import time

# BEGIN ALGORITHM
class _Invalid(Exception):
    """Raised internally when the stream is malformed."""


# Length symbols 257..285: base length and number of extra bits.
_LEN_BASE = (3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31,
             35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258)
_LEN_EXTRA = (0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2,
              3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0)
# Distance symbols 0..29: base distance and number of extra bits.
_DIST_BASE = (1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193,
              257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145,
              8193, 12289, 16385, 24577)
_DIST_EXTRA = (0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6,
               7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13)
# Order in which the code-length code lengths are transmitted.
_CL_ORDER = (16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15)

# Lookup-table entries pack (value << 4) | code_length, where "value" is
# pre-digested so the decode loop can use it directly:
#   literal/length table: 0..255 literal, 256 end of block,
#                         512 + (base << 3 | extra_bits) for length symbols,
#                         _BAD for symbols 286/287 and unassigned bit patterns;
#   distance table:       base << 4 | extra_bits, or _BAD for 30/31/unassigned.
_BAD = 0x7FFFFF
_LEN_OFFSET = 512


def _lit_value(sym: int) -> int:
    if sym <= 256:
        return sym
    if sym < 286:
        i = sym - 257
        return _LEN_OFFSET + (_LEN_BASE[i] << 3 | _LEN_EXTRA[i])
    return _BAD


def _dist_value(sym: int) -> int:
    if sym < 30:
        return _DIST_BASE[sym] << 4 | _DIST_EXTRA[sym]
    return _BAD


def _cl_value(sym: int) -> int:
    return sym


def _build_table(lengths, value_of) -> tuple[list[int], int]:
    """Build a single-level lookup table for a canonical Huffman code.

    Returns (table, bits): index the table with the next `bits` input bits
    (LSB first) to get (value << 4) | code_length.
    Raises _Invalid if the code lengths are over-subscribed.
    """
    counts = [0] * 16
    for n in lengths:
        counts[n] += 1
    counts[0] = 0
    left = 1
    for n in range(1, 16):
        left = (left << 1) - counts[n]
        if left < 0:
            raise _Invalid

    max_bits = max(lengths, default=0)
    size = 1 << max_bits
    table = [_BAD << 4] * size

    next_code = [0] * 16
    code = 0
    for n in range(1, 16):
        code = (code + counts[n - 1]) << 1
        next_code[n] = code

    for sym, n in enumerate(lengths):
        if n:
            code = next_code[n]
            next_code[n] = code + 1
            rev = int(format(code, f"0{n}b")[::-1], 2)
            # Every table index whose low n bits equal the reversed code.
            table[rev::1 << n] = [value_of(sym) << 4 | n] * ((size - rev + (1 << n) - 1) >> n)
    return table, max_bits


_FIXED_LIT = _build_table([8] * 144 + [9] * 112 + [7] * 24 + [8] * 8, _lit_value)
_FIXED_DIST = _build_table([5] * 30, _dist_value)


def inflate(stream: bytes) -> bytes | None:
    """The decompressed bytes, or None if the stream is malformed."""
    try:
        return _inflate(stream)
    except _Invalid:
        return None


def _inflate(data: bytes) -> bytes:
    from_bytes = int.from_bytes
    size = len(data)
    # Refilling from beyond this offset means the input ended too early. The
    # slack lets the bit buffer read ahead past the last byte harmlessly; the
    # exact check on consumed bits happens at the end of each block.
    limit = size + 16
    out = bytearray()
    # Bit buffer: `cnt` valid bits in `buf`, LSB first; `pos` is the next byte to load.
    buf = cnt = pos = 0

    while True:
        if cnt < 3:
            buf |= from_bytes(data[pos:pos + 8], "little") << cnt
            pos += 8
            cnt += 64
        final = buf & 1
        btype = (buf >> 1) & 3
        buf >>= 3
        cnt -= 3

        if btype == 0:
            # Stored block: drop to a byte boundary, then LEN, NLEN, raw bytes.
            cnt -= cnt & 7
            pos -= cnt >> 3
            buf = cnt = 0
            if pos + 4 > size:
                raise _Invalid
            length = data[pos] | data[pos + 1] << 8
            nlength = data[pos + 2] | data[pos + 3] << 8
            if length != nlength ^ 0xFFFF:
                raise _Invalid
            pos += 4
            if pos + length > size:
                raise _Invalid
            out += data[pos:pos + length]
            pos += length
        elif btype == 3:
            raise _Invalid
        else:
            if btype == 1:
                lit_table, lit_bits = _FIXED_LIT
                dist_table, dist_bits = _FIXED_DIST
            else:
                while cnt < 14 + 19 * 3:  # HLIT, HDIST, HCLEN and up to 19 3-bit lengths
                    buf |= from_bytes(data[pos:pos + 8], "little") << cnt
                    pos += 8
                    cnt += 64
                hlit = (buf & 31) + 257
                hdist = ((buf >> 5) & 31) + 1
                hclen = ((buf >> 10) & 15) + 4
                buf >>= 14
                cnt -= 14

                cl_lengths = [0] * 19
                for i in range(hclen):
                    cl_lengths[_CL_ORDER[i]] = buf & 7
                    buf >>= 3
                cnt -= 3 * hclen
                cl_table, cl_bits = _build_table(cl_lengths, _cl_value)
                cl_mask = (1 << cl_bits) - 1

                total = hlit + hdist
                lengths = []
                while len(lengths) < total:
                    if cnt < 14:
                        if pos > limit:
                            raise _Invalid
                        buf |= from_bytes(data[pos:pos + 8], "little") << cnt
                        pos += 8
                        cnt += 64
                    entry = cl_table[buf & cl_mask]
                    n = entry & 15
                    if not n:
                        raise _Invalid
                    buf >>= n
                    cnt -= n
                    sym = entry >> 4
                    if sym < 16:
                        lengths.append(sym)
                        continue
                    if sym == 16:
                        if not lengths:
                            raise _Invalid
                        value = lengths[-1]
                        repeat = 3 + (buf & 3)
                        buf >>= 2
                        cnt -= 2
                    elif sym == 17:
                        value = 0
                        repeat = 3 + (buf & 7)
                        buf >>= 3
                        cnt -= 3
                    else:
                        value = 0
                        repeat = 11 + (buf & 127)
                        buf >>= 7
                        cnt -= 7
                    if len(lengths) + repeat > total:
                        raise _Invalid
                    lengths += [value] * repeat

                lit_table, lit_bits = _build_table(lengths[:hlit], _lit_value)
                dist_table, dist_bits = _build_table(lengths[hlit:], _dist_value)

            lit_mask = (1 << lit_bits) - 1
            dist_mask = (1 << dist_bits) - 1

            # Each symbol needs at most 15 + 5 + 15 + 13 = 48 bits; refill
            # 64 bits at a time whenever fewer than that are buffered.
            while True:
                if cnt < 48:
                    if pos > limit:
                        raise _Invalid
                    buf |= from_bytes(data[pos:pos + 8], "little") << cnt
                    pos += 8
                    cnt += 64
                entry = lit_table[buf & lit_mask]
                n = entry & 15
                buf >>= n
                cnt -= n
                value = entry >> 4
                if value < 256:
                    out.append(value)
                    continue
                if value == 256:
                    break
                if value == _BAD:
                    raise _Invalid
                value -= _LEN_OFFSET
                extra = value & 7
                length = (value >> 3) + (buf & ((1 << extra) - 1))
                buf >>= extra
                cnt -= extra

                entry = dist_table[buf & dist_mask]
                value = entry >> 4
                if value == _BAD:
                    raise _Invalid
                n = entry & 15
                buf >>= n
                extra = value & 15
                dist = (value >> 4) + (buf & ((1 << extra) - 1))
                buf >>= extra
                cnt -= n + extra

                start = len(out) - dist
                if start < 0:
                    raise _Invalid
                if length <= dist:
                    out += out[start:start + length]
                elif dist == 1:
                    out += out[-1:] * length
                else:
                    chunk = out[start:]
                    out += chunk * (length // dist) + chunk[:length % dist]

        # The bits actually consumed must lie within the input.
        if (pos << 3) - cnt > size << 3:
            raise _Invalid
        if final:
            return bytes(out)
# END ALGORITHM


def main() -> None:
    with open(sys.argv[1], "rb") as f:
        stream = f.read()

    start = time.perf_counter_ns()
    out = inflate(stream)
    elapsed = time.perf_counter_ns() - start

    sys.stdout.buffer.write(out if out is not None else b"invalid input\n")
    print(f"time_ns={elapsed}", file=sys.stderr)


main()
