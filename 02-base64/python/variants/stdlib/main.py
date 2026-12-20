"""Base64 decoding with the standard library: binascii does the work in C."""
import binascii
import sys
import time

# BEGIN ALGORITHM
ALPHABET = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/")


def decode(text: bytes) -> bytes | None:
    """The decoded bytes, or None if the text is not valid Base64 without padding."""
    if len(text) % 4 or not ALPHABET.issuperset(text):
        return None
    return binascii.a2b_base64(text, strict_mode=True)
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
