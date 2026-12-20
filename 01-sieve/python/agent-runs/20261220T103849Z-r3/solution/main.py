"""Sieve of Eratosthenes: count the primes up to N and find the largest one."""
import sys
import time


# BEGIN ALGORITHM
from math import isqrt

# Odd numbers only: index i stands for the number 2*i + 1.
_SEGMENT_SIZE = 1 << 20             # indices per segment (covers 2**21 integers)
_PRESIEVE_PRIMES = (3, 5, 7, 11, 13, 17)
_PRESIEVE_PERIOD = 3 * 5 * 7 * 11 * 13 * 17   # pattern period in index space


def _base_primes(limit: int) -> list[int]:
    """Odd primes p <= limit, by a simple odd-only sieve."""
    if limit < 3:
        return []
    size = (limit - 1) // 2 + 1                 # indices 0..(limit-1)//2
    flags = bytearray([1]) * size
    flags[0] = 0                                # 1 is not prime
    for i in range(1, (isqrt(limit) - 1) // 2 + 1):
        if flags[i]:
            p = 2 * i + 1
            start = p * p // 2
            flags[start::p] = bytes(len(range(start, size, p)))
    return [2 * i + 1 for i, f in enumerate(flags) if f]


def _presieve_tile(length: int) -> bytes:
    """Periodic flags with multiples of the pre-sieve primes cleared, covering `length` indices."""
    pattern = bytearray([1]) * _PRESIEVE_PERIOD
    for p in _PRESIEVE_PRIMES:
        start = p // 2                          # index of p itself
        pattern[start::p] = bytes(len(range(start, _PRESIEVE_PERIOD, p)))
    reps = -(-length // _PRESIEVE_PERIOD)
    return bytes(pattern * reps)[:length]


def sieve(n: int) -> tuple[int, int]:
    """Count the primes p <= n and find the largest one. Returns (count, largest)."""
    if n < 2:
        return 0, 0
    if n < 3:
        return 1, 2

    total = (n - 1) // 2 + 1                    # odd indices 0..(n-1)//2
    seg_size = min(_SEGMENT_SIZE, total)
    period = _PRESIEVE_PERIOD
    tile = _presieve_tile(seg_size + period)
    zeros = memoryview(bytes(seg_size // 3 + 1))   # stride >= 3, so at most this many hits

    sieving = [p for p in _base_primes(isqrt(n)) if p not in _PRESIEVE_PRIMES]
    # Next index (relative to the current segment start) to clear for each sieving prime.
    offsets = [p * p // 2 for p in sieving]

    count = 1                                   # the prime 2
    largest = 2
    seg = bytearray(seg_size)
    for lo in range(0, total, seg_size):
        size = min(seg_size, total - lo)
        if size != seg_size:
            seg = bytearray(size)
        phase = lo % period
        seg[:] = tile[phase:phase + size]
        if lo == 0:
            seg[0] = 0                          # 1 is not prime
            for p in _PRESIEVE_PRIMES:
                if p // 2 < size:
                    seg[p // 2] = 1

        for k, p in enumerate(sieving):
            start = offsets[k]
            if start < size:
                hits = (size - 1 - start) // p + 1
                seg[start::p] = zeros[:hits]
                offsets[k] = start + hits * p - size
            else:
                offsets[k] = start - size

        found = seg.count(1)
        if found:
            count += found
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
