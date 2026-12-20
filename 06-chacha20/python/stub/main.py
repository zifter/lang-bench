"""ChaCha20 (RFC 8439): encrypt a message. A benchmark, not production crypto: use a vetted library for that."""
import struct
import sys
import time

# BEGIN ALGORITHM
def xor_stream(key: bytes, counter: int, nonce: bytes, data: bytes) -> bytes:
    """Encrypt (or decrypt) data with ChaCha20 (RFC 8439, section 2.4): the keystream blocks for
    counter, counter + 1, ... XORed into the data. Returns the result."""
    raise NotImplementedError
# END ALGORITHM


def main() -> None:
    with open(sys.argv[1], "rb") as f:
        raw = f.read()
    key, nonce, counter, data = raw[:32], raw[32:44], struct.unpack("<I", raw[44:48])[0], raw[48:]

    start = time.perf_counter_ns()
    out = xor_stream(key, counter, nonce, data)
    elapsed = time.perf_counter_ns() - start

    sys.stdout.buffer.write(out)
    print(f"time_ns={elapsed}", file=sys.stderr)


main()
