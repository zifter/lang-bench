"""Binary trees: allocate, walk and free many perfect binary trees (an allocator and GC stress test)."""
import sys
import time


# BEGIN ALGORITHM
import gc

# A node is a 2-tuple (left, right); a leaf is (None, None). Tuples are the cheapest
# container CPython can allocate, and every node, leaves included, is a fresh object.


def make_tree(depth: int) -> tuple:
    """Allocate a perfect binary tree of the given depth (depth 0 is a single leaf node)."""
    if depth <= 1:
        # Build leaves from a local so the compiler cannot fold them into one shared constant.
        leaf = None
        if depth == 0:
            return (leaf, leaf)
        return ((leaf, leaf), (leaf, leaf))
    depth -= 1
    return (make_tree(depth), make_tree(depth))


def check_tree(node: tuple) -> int:
    """Walk the tree and count its nodes."""
    left, right = node
    if left is None:
        return 1
    return 1 + check_tree(left) + check_tree(right)


def run(max_depth: int, min_depth: int):
    """Build, walk and free the trees as described in PROMPT.md.
    Returns (stretch_check, [(iterations, depth, summed_check), ...], long_lived_check)."""
    # The trees are acyclic, so reference counting frees them; the cyclic GC would only
    # rescan millions of live tuples for nothing.
    gc_was_enabled = gc.isenabled()
    gc.disable()
    try:
        stretch_check = check_tree(make_tree(max_depth + 1))

        long_lived_tree = make_tree(max_depth)

        rounds = []
        for depth in range(min_depth, max_depth + 1, 2):
            iterations = 1 << (max_depth - depth + min_depth)
            total = 0
            for _ in range(iterations):
                total += check_tree(make_tree(depth))
            rounds.append((iterations, depth, total))

        long_lived_check = check_tree(long_lived_tree)
        return stretch_check, rounds, long_lived_check
    finally:
        if gc_was_enabled:
            gc.enable()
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
