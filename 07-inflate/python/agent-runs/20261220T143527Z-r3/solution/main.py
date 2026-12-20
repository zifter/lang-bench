"""Inflate: decompress a raw DEFLATE stream (RFC 1951), in pure Python."""
import sys
import time

# BEGIN ALGORITHM
# Bits are consumed LSB-first from an int `bitbuf` holding `bitcnt` valid bits.
#
# Decoding tables are flat lists indexed by the next `maxlen` bits of the stream (each code is
# replicated across every slot whose low bits match it). Entries are packed ints whose low 4 bits
# are the code length:
#   literal/length table:  literal    -> lit << 4 | len                  (< 4096)
#                          end-block  -> 4096 | len                      (< 4112)
#                          bad symbol -> 4112 | len                      (< 4864)
#                          length     -> (base + 16) << 8 | extra << 4 | len
#   distance table:        distance   -> base << 8 | extra << 4 | len;   0 for a bad symbol
#   code-length table:     symbol     -> sym << 4 | len;                 -1 for an unused slot

_EOB = 4096
_LIT_INVALID = 4112
_LEN_OFFSET = 16
_LEN_MIN_ENTRY = (3 + _LEN_OFFSET) << 8

_LENGTH_BASE = (3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31,
                35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258)
_LENGTH_EXTRA = (0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2,
                 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0)
_DIST_BASE = (1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193,
              257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145,
              8193, 12289, 16385, 24577)
_DIST_EXTRA = (0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6,
               7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13)
_CL_ORDER = (16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15)

# Per-symbol entry payloads (without the code length); None marks a symbol that is never valid.
_LIT_PAYLOAD = ([lit << 4 for lit in range(256)] + [_EOB]
                + [(b + _LEN_OFFSET) << 8 | e << 4 for b, e in zip(_LENGTH_BASE, _LENGTH_EXTRA)]
                + [None, None])
_DIST_PAYLOAD = [b << 8 | e << 4 for b, e in zip(_DIST_BASE, _DIST_EXTRA)] + [None, None]
_CL_PAYLOAD = [sym << 4 for sym in range(19)]


class _Malformed(Exception):
    """Raised internally when the stream is not valid DEFLATE."""


def _build_table(lengths, payload, invalid):
    """Return (table, mask) for a canonical Huffman code; raise _Malformed if over-subscribed."""
    counts = [0] * 16
    for length in lengths:
        counts[length] += 1
    counts[0] = 0
    left = 1
    code = 0
    next_code = [0] * 16
    for length in range(1, 16):
        left = (left << 1) - counts[length]
        if left < 0:
            raise _Malformed
        code = (code + counts[length - 1]) << 1
        next_code[length] = code
    size = 1 << max(lengths, default=0)
    table = [invalid] * size
    for sym, length in enumerate(lengths):
        if not length:
            continue
        code = next_code[length]
        next_code[length] = code + 1
        value = payload[sym]
        if value is None:
            continue
        rev = int(format(code, f"0{length}b")[::-1], 2)
        table[rev::1 << length] = [value | length] * (size >> length)
    return table, size - 1


_fixed_tables = None


def _fixed():
    global _fixed_tables
    if _fixed_tables is None:
        lit_lengths = [8] * 144 + [9] * 112 + [7] * 24 + [8] * 8
        _fixed_tables = (_build_table(lit_lengths, _LIT_PAYLOAD, _LIT_INVALID),
                         _build_table([5] * 32, _DIST_PAYLOAD, 0))
    return _fixed_tables


def inflate(stream: bytes) -> bytes | None:
    """The decompressed bytes, or None if the stream is malformed."""
    try:
        return _inflate(stream)
    except _Malformed:
        return None


def _inflate(data):
    n = len(data)
    # Past the end, refills read zero bits. Refilling at or beyond this offset proves that
    # bits past the end were already consumed, so the stream is truncated.
    limit = n + 16
    from_bytes = int.from_bytes
    out = bytearray()
    append = out.append
    bitbuf = bitcnt = pos = 0

    final = 0
    while not final:
        if bitcnt < 48:
            if pos >= limit:
                raise _Malformed
            bitbuf |= from_bytes(data[pos:pos + 6], "little") << bitcnt
            pos += 6
            bitcnt += 48
        final = bitbuf & 1
        btype = (bitbuf >> 1) & 3
        bitbuf >>= 3
        bitcnt -= 3

        if btype == 0:
            # Stored block: drop bits up to a byte boundary, then copy straight from the input.
            start = pos - (bitcnt >> 3)
            bitbuf = bitcnt = 0
            if start + 4 > n:
                raise _Malformed
            length = data[start] | data[start + 1] << 8
            if length ^ 0xFFFF != data[start + 2] | data[start + 3] << 8:
                raise _Malformed
            start += 4
            pos = start + length
            if pos > n:
                raise _Malformed
            out += data[start:pos]
            continue

        if btype == 1:
            (lit, lmask), (dist, dmask) = _fixed()
        elif btype == 2:
            # At least 45 bits are buffered here, enough for the 14-bit counts.
            hlit = (bitbuf & 31) + 257
            hdist = ((bitbuf >> 5) & 31) + 1
            hclen = ((bitbuf >> 10) & 15) + 4
            bitbuf >>= 14
            bitcnt -= 14
            if bitcnt < 57:
                bitbuf |= from_bytes(data[pos:pos + 8], "little") << bitcnt
                pos += 8
                bitcnt += 64
            cl_lengths = [0] * 19
            for i in range(hclen):
                cl_lengths[_CL_ORDER[i]] = bitbuf & 7
                bitbuf >>= 3
            bitcnt -= 3 * hclen
            cl, cmask = _build_table(cl_lengths, _CL_PAYLOAD, -1)

            total = hlit + hdist
            lengths = []
            while len(lengths) < total:
                if bitcnt < 16:
                    if pos >= limit:
                        raise _Malformed
                    bitbuf |= from_bytes(data[pos:pos + 6], "little") << bitcnt
                    pos += 6
                    bitcnt += 48
                e = cl[bitbuf & cmask]
                if e < 0:
                    raise _Malformed
                c = e & 15
                bitbuf >>= c
                bitcnt -= c
                sym = e >> 4
                if sym < 16:
                    lengths.append(sym)
                    continue
                if sym == 16:
                    if not lengths:
                        raise _Malformed
                    repeat = 3 + (bitbuf & 3)
                    bitbuf >>= 2
                    bitcnt -= 2
                    value = lengths[-1]
                elif sym == 17:
                    repeat = 3 + (bitbuf & 7)
                    bitbuf >>= 3
                    bitcnt -= 3
                    value = 0
                else:
                    repeat = 11 + (bitbuf & 127)
                    bitbuf >>= 7
                    bitcnt -= 7
                    value = 0
                if len(lengths) + repeat > total:
                    raise _Malformed
                lengths += [value] * repeat
            lit, lmask = _build_table(lengths[:hlit], _LIT_PAYLOAD, _LIT_INVALID)
            dist, dmask = _build_table(lengths[hlit:], _DIST_PAYLOAD, 0)
        else:
            raise _Malformed

        # Huffman-coded body. 48 buffered bits cover the longest match: 15 + 5 + 15 + 13.
        while True:
            if bitcnt < 48:
                if pos >= limit:
                    raise _Malformed
                bitbuf |= from_bytes(data[pos:pos + 6], "little") << bitcnt
                pos += 6
                bitcnt += 48
            e = lit[bitbuf & lmask]
            c = e & 15
            bitbuf >>= c
            if e < 4096:
                bitcnt -= c
                append(e >> 4)
                continue
            if e < _LEN_MIN_ENTRY:
                if e < _LIT_INVALID:
                    bitcnt -= c
                    break
                raise _Malformed
            extra = (e >> 4) & 15
            length = (e >> 8) - _LEN_OFFSET + (bitbuf & ((1 << extra) - 1))
            bitbuf >>= extra
            used = c + extra
            e = dist[bitbuf & dmask]
            if not e:
                raise _Malformed
            c = e & 15
            bitbuf >>= c
            extra = (e >> 4) & 15
            distance = (e >> 8) + (bitbuf & ((1 << extra) - 1))
            bitbuf >>= extra
            bitcnt -= used + c + extra
            start = len(out) - distance
            if start < 0:
                raise _Malformed
            if length <= distance:
                out += out[start:start + length]
            elif distance == 1:
                out += out[-1:] * length
            else:
                q, r = divmod(length, distance)
                pattern = out[start:]
                out += pattern * q + pattern[:r]

    if pos * 8 - bitcnt > n * 8:
        raise _Malformed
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
