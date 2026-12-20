"""Binary trees: allocate, walk and free many perfect binary trees (an allocator and GC stress test)."""
import sys
import time


# BEGIN ALGORITHM
def make(depth: int):
    # a node is a (left, right) tuple; a leaf is (None, None)
    return (make(depth - 1), make(depth - 1)) if depth > 0 else (None, None)


def check(node) -> int:
    left, right = node
    return 1 if left is None else 1 + check(left) + check(right)


def run(max_depth: int, min_depth: int):
    stretch = check(make(max_depth + 1))  # freed as soon as the walk returns
    long_lived = make(max_depth)
    rounds = []
    for depth in range(min_depth, max_depth + 1, 2):
        iterations = 1 << (max_depth - depth + min_depth)
        rounds.append((iterations, depth, sum(check(make(depth)) for _ in range(iterations))))
    return stretch, rounds, check(long_lived)
# END ALGORITHM


def main() -> None:
    with open(sys.argv[1]) as f:
        n = int(f.read())
    min_depth, max_depth = 4, max(6, n)

    start = time.perf_counter_ns()
    stretch, rounds, long_lived = run(max_depth, min_depth)
    elapsed = time.perf_counter_ns() - start

    print(f"stretch tree of depth {max_depth + 1}\t check: {stretch}")
    for iterations, depth, total in rounds:
        print(f"{iterations}\t trees of depth {depth}\t check: {total}")
    print(f"long lived tree of depth {max_depth}\t check: {long_lived}")
    print(f"time_ns={elapsed}", file=sys.stderr)


main()
