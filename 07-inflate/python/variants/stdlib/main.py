"""Inflate with the standard library: zlib (a C library) does the work."""
import sys
import time
import zlib

# BEGIN ALGORITHM
def inflate(stream: bytes) -> bytes | None:
    """The decompressed bytes, or None if the stream is malformed."""
    decompressor = zlib.decompressobj(-15)  # raw DEFLATE, no zlib header
    try:
        out = decompressor.decompress(stream) + decompressor.flush()
    except zlib.error:
        return None
    return out if decompressor.eof else None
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
