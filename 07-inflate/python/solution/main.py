"""Inflate: decompress a raw DEFLATE stream (RFC 1951), in pure Python."""
import sys
import time
from functools import cache

# BEGIN ALGORITHM
class Malformed(Exception):
    """Any malformed stream."""


class BitReader:
    """Reads bits least-significant first, as DEFLATE packs them."""

    def __init__(self, data: bytes):
        self.data, self.pos, self.bits, self.count = data, 0, 0, 0

    def peek(self, n: int) -> int:
        while self.count < n and self.pos < len(self.data):
            self.bits |= self.data[self.pos] << self.count
            self.pos += 1
            self.count += 8
        return self.bits & ((1 << n) - 1)

    def consume(self, n: int) -> None:
        if n > self.count:
            raise Malformed("the stream ended inside a code")
        self.bits >>= n
        self.count -= n

    def take(self, n: int) -> int:
        value = self.peek(n)
        self.consume(n)
        return value

    def align_to_byte(self) -> None:
        """Drops the bits up to the next byte boundary and returns the reader to whole bytes."""
        self.consume(self.count % 8)
        self.pos -= self.count // 8
        self.bits = self.count = 0

    def take_bytes(self, n: int) -> bytes:
        if len(self.data) - self.pos < n:
            raise Malformed("truncated stored block")
        chunk = self.data[self.pos : self.pos + n]
        self.pos += n
        return chunk


class Huffman:
    """A canonical Huffman code as a lookup table indexed by the next `bits` input bits.
    Each entry is (symbol, code length); None marks a bit pattern that is no code."""

    def __init__(self, lengths):
        count = [0] * 16
        for length in lengths:
            count[length] += 1
        count[0] = 0
        left, self.bits = 1, 0
        for length in range(1, 16):
            left = left * 2 - count[length]
            if left < 0:
                raise Malformed("over-subscribed code")
            if count[length]:
                self.bits = length
        next_code, code = [0] * 16, 0
        for length in range(1, 16):
            code = (code + count[length - 1]) << 1
            next_code[length] = code
        self.table = [None] * (1 << self.bits)
        for symbol, length in enumerate(lengths):
            if length:
                reversed_code = int(f"{next_code[length]:0{length}b}"[::-1], 2)
                next_code[length] += 1
                for i in range(reversed_code, len(self.table), 1 << length):
                    self.table[i] = (symbol, length)

    def decode(self, reader: BitReader) -> int:
        entry = self.table[reader.peek(self.bits)]
        if entry is None:
            raise Malformed("no such code")
        reader.consume(entry[1])
        return entry[0]


LENGTH_BASE = (3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163,
               195, 227, 258)
LENGTH_EXTRA = (0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0)
DIST_BASE = (1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073,
             4097, 6145, 8193, 12289, 16385, 24577)
DIST_EXTRA = (0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13)
CLEN_ORDER = (16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15)


def inflate_block(reader: BitReader, out: bytearray, lit: Huffman, dist: Huffman) -> None:
    while True:
        symbol = lit.decode(reader)
        if symbol < 256:
            out.append(symbol)
        elif symbol == 256:
            return
        elif symbol <= 285:
            length = LENGTH_BASE[symbol - 257] + reader.take(LENGTH_EXTRA[symbol - 257])
            dsym = dist.decode(reader)
            if dsym > 29:
                raise Malformed("bad distance symbol")
            distance = DIST_BASE[dsym] + reader.take(DIST_EXTRA[dsym])
            if distance > len(out):
                raise Malformed("distance too far back")
            start = len(out) - distance
            if distance >= length:
                out += out[start : start + length]
            else:  # the copy overlaps what it writes: repeat the last `distance` bytes
                chunk = out[start:]
                out += (chunk * (length // distance + 1))[:length]
        else:
            raise Malformed("bad literal/length symbol")


def dynamic_codes(reader: BitReader) -> tuple[Huffman, Huffman]:
    nlit, ndist, nclen = reader.take(5) + 257, reader.take(5) + 1, reader.take(4) + 4
    clen = [0] * 19
    for i in CLEN_ORDER[:nclen]:
        clen[i] = reader.take(3)
    clcode = Huffman(clen)
    lengths = []
    while len(lengths) < nlit + ndist:
        symbol = clcode.decode(reader)
        if symbol < 16:
            lengths.append(symbol)
            continue
        if symbol == 16:
            if not lengths:
                raise Malformed("repeat with nothing to repeat")
            value, repeat = lengths[-1], 3 + reader.take(2)
        elif symbol == 17:
            value, repeat = 0, 3 + reader.take(3)
        else:
            value, repeat = 0, 11 + reader.take(7)
        if len(lengths) + repeat > nlit + ndist:
            raise Malformed("repeat past the end")
        lengths += [value] * repeat
    return Huffman(lengths[:nlit]), Huffman(lengths[nlit:])


@cache
def fixed_codes() -> tuple[Huffman, Huffman]:
    lit = [8] * 144 + [9] * 112 + [7] * 24 + [8] * 8
    return Huffman(lit), Huffman([5] * 30)


def inflate(stream: bytes) -> bytes | None:
    """The decompressed bytes, or None if the stream is malformed."""
    reader, out = BitReader(stream), bytearray()
    try:
        last = 0
        while not last:
            last, kind = reader.take(1), reader.take(2)
            if kind == 0:
                reader.align_to_byte()
                header = reader.take_bytes(4)
                length, nlength = int.from_bytes(header[:2], "little"), int.from_bytes(header[2:], "little")
                if length != nlength ^ 0xFFFF:
                    raise Malformed("stored length mismatch")
                out += reader.take_bytes(length)
            elif kind == 1:
                inflate_block(reader, out, *fixed_codes())
            elif kind == 2:
                inflate_block(reader, out, *dynamic_codes(reader))
            else:
                raise Malformed("block type 3")
    except Malformed:
        return None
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
