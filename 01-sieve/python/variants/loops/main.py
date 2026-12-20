"""Sieve of Eratosthenes with plain loops: the same steps as the C++, Go and Rust versions, one by one."""
import sys
import time


# BEGIN ALGORITHM
def sieve(n: int) -> tuple[int, int]:
    composite = [False] * (n + 1)
    p = 2
    while p * p <= n:
        if not composite[p]:
            for m in range(p * p, n + 1, p):
                composite[m] = True
        p += 1
    count = largest = 0
    for i in range(2, n + 1):
        if not composite[i]:
            count += 1
            largest = i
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
