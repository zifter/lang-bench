"""Binary trees: allocate, walk and free many perfect binary trees (an allocator and GC stress test)."""
import sys
import time


# BEGIN ALGORITHM
def run(max_depth: int, min_depth: int):
    """Build, walk and free the trees as described in PROMPT.md.
    Returns (stretch_check, [(iterations, depth, summed_check), ...], long_lived_check)."""
    raise NotImplementedError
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
