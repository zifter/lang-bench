"""Sieve of Eratosthenes: count the primes up to N and find the largest one."""
import sys
import time


# BEGIN ALGORITHM
from math import isqrt

_WHEEL_PRIMES = (3, 5, 7, 11, 13)
_SEGMENT = 1 << 20  # odd numbers per segment (one byte of sieve state each)


def _base_primes(limit: int) -> list[int]:
    """Odd primes <= limit, by a simple odd-only sieve."""
    if limit < 3:
        return []
    size = (limit - 1) // 2  # index i stands for 2*i + 1, i in [1, size]
    flags = bytearray([1]) * (size + 1)
    flags[0] = 0
    for i in range(1, (isqrt(limit) - 1) // 2 + 1):
        if flags[i]:
            p = 2 * i + 1
            start = (p * p - 1) // 2
            flags[start::p] = bytes(len(range(start, size + 1, p)))
    return [2 * i + 1 for i, f in enumerate(flags) if f]


def sieve(n: int) -> tuple[int, int]:
    """Count the primes p <= n and find the largest one. Returns (count, largest)."""
    if n < 2:
        return 0, 0
    if n == 2:
        return 1, 2

    # Odd-only segmented sieve: index i represents the odd number 2*i + 1.
    total = (n - 1) // 2 + 1  # indices 0..total-1 cover the odd numbers 1..n
    wheel = [p for p in _WHEEL_PRIMES if p <= n]
    sieving = [p for p in _base_primes(isqrt(n)) if p not in wheel]

    # Repeating pattern with the odd multiples of the wheel primes pre-cleared,
    # so each segment starts as a copy instead of being sieved by them.
    period = 1
    for p in wheel:
        period *= p
    pattern_len = _SEGMENT + period
    pattern = bytearray([1]) * pattern_len
    for p in wheel:
        start = (p - 1) // 2  # index of p; its odd multiples follow every p indices
        pattern[start::p] = bytes(len(range(start, pattern_len, p)))
    pattern = memoryview(pattern)

    zeros = memoryview(bytes(_SEGMENT // 17 + 1))
    # next_index[k] is the next index to cross off for sieving[k], starting at p*p.
    next_index = [(p * p - 1) // 2 for p in sieving]

    count, largest = 1, 2  # the prime 2
    for lo in range(0, total, _SEGMENT):
        size = min(_SEGMENT, total - lo)
        off = lo % period
        seg = bytearray(pattern[off:off + size])
        if lo == 0:
            seg[0] = 0  # 1 is not prime
            for p in wheel:
                seg[(p - 1) // 2] = 1
        for k, p in enumerate(sieving):
            s = next_index[k] - lo
            if s >= size:
                continue
            m = (size - 1 - s) // p + 1
            seg[s::p] = zeros[:m]
            next_index[k] = lo + s + m * p
        c = seg.count(1)
        if c:
            count += c
            largest = 2 * (lo + seg.rfind(1)) + 1
    return count, largest
# END ALGORITHM


def main() -> None:
    with open(sys.argv[1]) as f:
        n = int(f.read())

    start = time.perf_counter_ns()
    count, largest = sieve(n)
    elapsed = time.perf_counter_ns() - start

    print(count, largest)
    print(f"time_ns={elapsed}", file=sys.stderr)


main()
