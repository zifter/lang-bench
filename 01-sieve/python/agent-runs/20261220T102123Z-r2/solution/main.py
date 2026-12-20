"""Sieve of Eratosthenes: count the primes up to N and find the largest one."""
import sys
import time


# BEGIN ALGORITHM
from bisect import bisect_left
from itertools import compress
from math import isqrt, prod

# All sieve arrays are odd-only: index i stands for the number 2*i + 1.

# Small primes removed by copying a precomputed periodic pattern instead of crossing off.
_PRESIEVE_PRIMES = (3, 5, 7, 11, 13)
_PRESIEVE_PERIOD = prod(_PRESIEVE_PRIMES)  # in index space each prime p repeats with period p

# Segment length in indices (bytes); each segment covers 2 * _SEGMENT_SIZE numbers.
_SEGMENT_SIZE = 1 << 19


def _odd_primes_up_to(limit: int) -> list[int]:
    """Return the odd primes <= limit using a plain odd-only sieve."""
    if limit < 3:
        return []
    size = (limit + 1) // 2
    flags = bytearray([1]) * size
    flags[0] = 0  # 1 is not prime
    for i in range(1, (isqrt(limit) - 1) // 2 + 1):
        if flags[i]:
            p = 2 * i + 1
            start = p * p // 2
            flags[start::p] = bytes((size - 1 - start) // p + 1)
    return [2 * i + 1 for i in compress(range(size), flags)]


def _presieve_tile(length: int) -> bytearray:
    """Pattern with multiples of the pre-sieve primes cleared, long enough for any segment offset."""
    pattern = bytearray([1]) * _PRESIEVE_PERIOD
    for p in _PRESIEVE_PRIMES:
        start = p // 2
        pattern[start::p] = bytes((_PRESIEVE_PERIOD - 1 - start) // p + 1)
    return pattern * (length // _PRESIEVE_PERIOD + 2)


def sieve(n: int) -> tuple[int, int]:
    """Count the primes p <= n and find the largest one. Returns (count, largest)."""
    if n < 2:
        return 0, 0

    total = (n + 1) // 2  # number of odd numbers 1, 3, ..., <= n
    base = [p for p in _odd_primes_up_to(isqrt(n)) if p not in _PRESIEVE_PRIMES]
    # Absolute index of the next multiple to cross off for each base prime, starting at p*p.
    next_index = [p * p // 2 for p in base]
    first_index = next_index[:]  # increasing, used to find which primes are active

    segment_size = min(_SEGMENT_SIZE, total)
    tile = _presieve_tile(segment_size)
    zeros = memoryview(bytes(segment_size))

    count = 1  # the prime 2
    last_lo, last_segment = -1, None

    for lo in range(0, total, segment_size):
        hi = min(lo + segment_size, total)
        length = hi - lo
        offset = lo % _PRESIEVE_PERIOD
        segment = tile[offset:offset + length]

        if lo == 0:
            segment[0] = 0  # 1 is not prime
            for p in _PRESIEVE_PRIMES:
                if p // 2 < length:
                    segment[p // 2] = 1  # restore the pre-sieve primes themselves

        last = hi - 1
        for k in range(bisect_left(first_index, hi)):
            start = next_index[k]
            if start <= last:
                p = base[k]
                hits = (last - start) // p + 1
                segment[start - lo::p] = zeros[:hits]
                next_index[k] = start + hits * p

        if found := segment.count(1):
            count += found
            last_lo, last_segment = lo, segment

    if last_segment is None:
        return count, 2
    return count, 2 * (last_lo + last_segment.rfind(1)) + 1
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
