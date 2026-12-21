"""Inflate: decompress a raw DEFLATE stream (RFC 1951), in pure Python."""
import sys
import time

# BEGIN ALGORITHM
def inflate(stream: bytes) -> bytes | None:
    """The decompressed bytes, or None if the stream is malformed."""
    raise NotImplementedError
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
