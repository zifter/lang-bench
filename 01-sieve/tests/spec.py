r"""Count the primes up to N and print the largest one.

Input: a text file with one integer N (2 <= N <= 10^9) and a newline.
Output: "<count> <largest>\n" — the number of primes p <= N and the largest such p."""

SIZES = {"S": 1_000_000, "M": 10_000_000, "L": 100_000_000}
KNOWN = {10: "4 7", 1_000_000: "78498 999983", 10_000_000: "664579 9999991", 100_000_000: "5761455 99999989"}


def bench_input(size):
    return f"{size}\n".encode()


def public_cases():
    return {f"n{n}": f"{n}\n".encode() for n in (2, 3, 10, 100, 7919, 1_000_000)}


def hidden_cases(seed):
    import random
    r = random.Random(seed)
    return {f"hidden{i}": f"{r.randint(2, 3_000_000)}\n".encode() for i in range(5)}


def reference(inp: bytes) -> bytes:
    n = int(inp)
    if n in KNOWN:
        return (KNOWN[n] + "\n").encode()
    # trial division over a separate small sieve: independent of every solution's code path
    flags = bytearray([1]) * (n + 1)
    flags[0:2] = b"\0\0"
    i = 2
    while i * i <= n:
        if flags[i]:
            flags[i * i :: i] = bytes(len(range(i * i, n + 1, i)))
        i += 1
    return f"{flags.count(1)} {flags.rindex(1)}\n".encode()
