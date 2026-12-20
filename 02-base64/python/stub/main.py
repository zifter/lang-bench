"""Base64 decoding (RFC 4648, standard alphabet, no padding, no whitespace), written by hand."""
import sys
import time

# BEGIN ALGORITHM
def decode(text: bytes) -> bytes | None:
    """Decode Base64 (standard alphabet, no padding, no whitespace).
    Returns the decoded bytes, or None if the text is not valid in this format."""
    raise NotImplementedError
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
