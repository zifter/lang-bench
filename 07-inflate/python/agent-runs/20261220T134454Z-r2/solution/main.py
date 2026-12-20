"""Inflate: decompress a raw DEFLATE stream (RFC 1951), in pure Python."""
import sys
import time

# BEGIN ALGORITHM
class _Malformed(Exception):
    """Raised internally when the DEFLATE stream is invalid."""


# Length symbols 257..285: base lengths and extra-bit counts (RFC 1951, 3.2.5).
_LEN_BASE = (3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31,
             35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258)
_LEN_EXTRA = (0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2,
              3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0)
# Distance symbols 0..29.
_DIST_BASE = (1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193,
              257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145,
              8193, 12289, 16385, 24577)
_DIST_EXTRA = (0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6,
               7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13)
# Order in which the code-length code lengths are transmitted.
_CL_ORDER = (16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15)

# Decode tables are lists indexed by the next `bits` input bits (LSB first).
# Each entry packs (value << 8) | (extra_bits << 4) | code_length, where a
# code_length of 0 marks a bit pattern with no valid symbol. Literal/length
# entries keep a symbol kind in bits 8-9 and their value from bit 10 up.
_LIT, _EOB, _LEN = 0, 1, 2


def _lit_entry(sym: int, length: int) -> int:
    if sym < 256:
        return (sym << 10) | (_LIT << 8) | length
    if sym == 256:
        return (_EOB << 8) | length
    if sym <= 285:
        i = sym - 257
        return (_LEN_BASE[i] << 10) | (_LEN << 8) | (_LEN_EXTRA[i] << 4) | length
    return 0  # symbols 286 and 287 are invalid


def _dist_entry(sym: int, length: int) -> int:
    if sym < 30:
        return (_DIST_BASE[sym] << 8) | (_DIST_EXTRA[sym] << 4) | length
    return 0  # symbols 30 and 31 are invalid


def _code_entry(sym: int, length: int) -> int:
    return (sym << 8) | length


def _build_table(lengths, make_entry) -> tuple[list[int], int]:
    """Build a canonical-Huffman lookup table; returns (table, index bit width)."""
    counts = [0] * 16
    for n in lengths:
        counts[n] += 1
    counts[0] = 0
    left = 1
    for n in range(1, 16):
        left = (left << 1) - counts[n]
        if left < 0:
            raise _Malformed("over-subscribed code")
    next_code = [0] * 16
    code = 0
    for n in range(1, 16):
        code = (code + counts[n - 1]) << 1
        next_code[n] = code
    max_len = max(lengths, default=0)
    size = 1 << max_len
    table = [0] * size
    for sym, n in enumerate(lengths):
        if not n:
            continue
        code = next_code[n]
        next_code[n] = code + 1
        entry = make_entry(sym, n)
        # Huffman codes are packed MSB first, so index by the reversed code.
        for i in range(int(f"{code:0{n}b}"[::-1], 2), size, 1 << n):
            table[i] = entry
    return table, max_len


_fixed_cache: list = []


def _fixed_tables():
    if not _fixed_cache:
        lit = [8] * 144 + [9] * 112 + [7] * 24 + [8] * 8
        _fixed_cache.append((_build_table(lit, _lit_entry), _build_table([5] * 32, _dist_entry)))
    return _fixed_cache[0]


def inflate(stream: bytes) -> bytes | None:
    """The decompressed bytes, or None if the stream is malformed."""
    try:
        return _inflate(stream)
    except _Malformed:
        return None


def _inflate(data: bytes) -> bytes:
    n = len(data)
    # Refills read 8 bytes at a time and yield zero bits past the end of the input;
    # `limit` bounds that overrun, and the final check below rejects any of it being used.
    limit = n + 16
    from_bytes = int.from_bytes
    out = bytearray()
    bitbuf = bitcnt = pos = 0

    while True:
        if bitcnt < 3:
            bitbuf |= from_bytes(data[pos:pos + 8], "little") << bitcnt
            pos += 8
            bitcnt += 64
        final = bitbuf & 1
        btype = (bitbuf >> 1) & 3
        bitbuf >>= 3
        bitcnt -= 3

        if btype == 0:
            # Stored block: drop to a byte boundary and give back unread whole bytes.
            pos -= bitcnt >> 3
            bitbuf = bitcnt = 0
            if pos + 4 > n:
                raise _Malformed("truncated stored header")
            size = data[pos] | (data[pos + 1] << 8)
            if size ^ (data[pos + 2] | (data[pos + 3] << 8)) != 0xFFFF:
                raise _Malformed("LEN/NLEN mismatch")
            pos += 4
            if pos + size > n:
                raise _Malformed("truncated stored data")
            out += data[pos:pos + size]
            pos += size
        elif btype == 3:
            raise _Malformed("block type 3")
        else:
            if btype == 1:
                (ltable, lbits), (dtable, dbits) = _fixed_tables()
            else:
                if bitcnt < 14:
                    bitbuf |= from_bytes(data[pos:pos + 8], "little") << bitcnt
                    pos += 8
                    bitcnt += 64
                hlit = (bitbuf & 31) + 257
                hdist = ((bitbuf >> 5) & 31) + 1
                hclen = ((bitbuf >> 10) & 15) + 4
                bitbuf >>= 14
                bitcnt -= 14
                cl_lengths = [0] * 19
                for i in range(hclen):
                    if bitcnt < 3:
                        bitbuf |= from_bytes(data[pos:pos + 8], "little") << bitcnt
                        pos += 8
                        bitcnt += 64
                    cl_lengths[_CL_ORDER[i]] = bitbuf & 7
                    bitbuf >>= 3
                    bitcnt -= 3
                ctable, cbits = _build_table(cl_lengths, _code_entry)
                cmask = (1 << cbits) - 1
                total = hlit + hdist
                lengths: list[int] = []
                while len(lengths) < total:
                    if bitcnt < 14:  # longest item: 7-bit code + 7 extra bits
                        if pos > limit:
                            raise _Malformed("truncated")
                        bitbuf |= from_bytes(data[pos:pos + 8], "little") << bitcnt
                        pos += 8
                        bitcnt += 64
                    e = ctable[bitbuf & cmask]
                    ln = e & 15
                    if not ln:
                        raise _Malformed("bad code-length code")
                    bitbuf >>= ln
                    bitcnt -= ln
                    sym = e >> 8
                    if sym < 16:
                        lengths.append(sym)
                        continue
                    if sym == 16:
                        if not lengths:
                            raise _Malformed("repeat with nothing to repeat")
                        value = lengths[-1]
                        count = 3 + (bitbuf & 3)
                        bitbuf >>= 2
                        bitcnt -= 2
                    elif sym == 17:
                        value = 0
                        count = 3 + (bitbuf & 7)
                        bitbuf >>= 3
                        bitcnt -= 3
                    else:
                        value = 0
                        count = 11 + (bitbuf & 127)
                        bitbuf >>= 7
                        bitcnt -= 7
                    if len(lengths) + count > total:
                        raise _Malformed("repeat past end")
                    lengths += [value] * count
                ltable, lbits = _build_table(lengths[:hlit], _lit_entry)
                dtable, dbits = _build_table(lengths[hlit:], _dist_entry)

            lmask = (1 << lbits) - 1
            dmask = (1 << dbits) - 1
            # Each iteration decodes one literal or one length/distance pair,
            # which needs at most 15 + 5 + 15 + 13 = 48 bits.
            while True:
                if bitcnt < 48:
                    if pos > limit:
                        raise _Malformed("truncated")
                    bitbuf |= from_bytes(data[pos:pos + 8], "little") << bitcnt
                    pos += 8
                    bitcnt += 64
                e = ltable[bitbuf & lmask]
                ln = e & 15
                if not ln:
                    raise _Malformed("bad literal/length code")
                bitbuf >>= ln
                bitcnt -= ln
                kind = (e >> 8) & 3
                if kind == _LIT:
                    out.append(e >> 10)
                    continue
                if kind == _EOB:
                    break
                extra = (e >> 4) & 15
                length = (e >> 10) + (bitbuf & ((1 << extra) - 1))
                bitbuf >>= extra

                e = dtable[bitbuf & dmask]
                dl = e & 15
                if not dl:
                    raise _Malformed("bad distance code")
                bitbuf >>= dl
                dextra = (e >> 4) & 15
                dist = (e >> 8) + (bitbuf & ((1 << dextra) - 1))
                bitbuf >>= dextra
                bitcnt -= extra + dl + dextra

                start = len(out) - dist
                if start < 0:
                    raise _Malformed("distance too far back")
                if length <= dist:
                    out += out[start:start + length]
                elif dist == 1:
                    out += out[-1:] * length
                else:
                    q, r = divmod(length, dist)
                    pattern = out[start:]
                    out += pattern * q + pattern[:r]

        if final:
            break

    if pos * 8 - bitcnt > n * 8:
        raise _Malformed("stream ends before its final block")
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
