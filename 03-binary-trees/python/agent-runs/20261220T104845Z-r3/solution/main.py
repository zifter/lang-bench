"""Binary trees: allocate, walk and free many perfect binary trees (an allocator and GC stress test)."""
import sys
import time


# BEGIN ALGORITHM
import gc

# A node is a (left, right) tuple; a leaf is (None, None). Tuples are the cheapest
# container CPython can allocate, which matters for an allocation-bound benchmark.
Node = tuple


def make_tree(depth: int) -> Node:
    """Allocate a fresh perfect binary tree of the given depth."""
    if depth:
        depth -= 1
        return (make_tree(depth), make_tree(depth))
    # Built from a variable rather than the literal (None, None), which the
    # compiler would fold into one shared constant: every leaf is a new object.
    empty = None
    return (empty, empty)


def check_tree(node: Node) -> int:
    """Walk the tree and count its nodes."""
    left, right = node
    if left is None:
        return 1
    return 1 + check_tree(left) + check_tree(right)


def run(max_depth: int, min_depth: int):
    """Build, walk and free the trees as described in PROMPT.md.
    Returns (stretch_check, [(iterations, depth, summed_check), ...], long_lived_check)."""
    # Trees are acyclic, so reference counting frees them; the cyclic collector
    # would only rescan millions of live tuples for nothing.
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
        del long_lived_tree
    finally:
        if gc_was_enabled:
            gc.enable()
    return stretch_check, rounds, long_lived_check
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
