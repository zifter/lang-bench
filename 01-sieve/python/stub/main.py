"""Sieve of Eratosthenes: count the primes up to N and find the largest one."""
import sys
import time


# BEGIN ALGORITHM
def sieve(n: int) -> tuple[int, int]:
    """Count the primes p <= n and find the largest one. Returns (count, largest)."""
    raise NotImplementedError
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
