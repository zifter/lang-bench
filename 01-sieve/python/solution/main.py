"""Sieve of Eratosthenes: count the primes up to N and find the largest one."""
import sys
import time


# BEGIN ALGORITHM
def sieve(n: int) -> tuple[int, int]:
    is_prime = bytearray([1]) * (n + 1)
    is_prime[0:2] = b"\x00\x00"
    for p in range(2, int(n**0.5) + 1):
        if is_prime[p]:
            # one slice assignment crosses out every multiple of p
            is_prime[p * p :: p] = bytes(len(range(p * p, n + 1, p)))
    return is_prime.count(1), is_prime.rindex(1)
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
