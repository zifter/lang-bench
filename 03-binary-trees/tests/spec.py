r"""Allocate, walk and free many perfect binary trees (the Benchmarks Game task).

Input: a text file with one integer n (0 <= n <= 24). Let min_depth = 4, max_depth = max(min_depth + 2, n).
1. Build a tree of depth max_depth + 1, count its nodes, print "stretch tree of depth D\t check: C", free it.
2. Build a long-lived tree of depth max_depth and keep it.
3. For depth = min_depth, min_depth + 2, ..., max_depth: build, count and free 2^(max_depth - depth + min_depth)
   trees of that depth; print "N\t trees of depth D\t check: SUM" with the summed node counts.
4. Print "long lived tree of depth D\t check: C" for the long-lived tree.
A tree of depth 0 is one node; a tree of depth d is a node with two subtrees of depth d - 1. Every tree must
really be allocated and walked: closed-form answers are not allowed (the judge reviews the code)."""

SIZES = {"S": 14, "M": 17, "L": 20}


def bench_input(size):
    return f"{size}\n".encode()


def public_cases():
    return {f"n{n}": f"{n}\n".encode() for n in (0, 4, 6, 7, 10)}


def hidden_cases(seed):
    return {"n9": b"9\n", "n12": b"12\n"}


def reference(inp: bytes) -> bytes:
    n = int(inp)
    min_d, max_d = 4, max(6, n)
    nodes = lambda d: 2 ** (d + 1) - 1  # noqa: E731
    lines = [f"stretch tree of depth {max_d + 1}\t check: {nodes(max_d + 1)}"]
    for d in range(min_d, max_d + 1, 2):
        it = 2 ** (max_d - d + min_d)
        lines.append(f"{it}\t trees of depth {d}\t check: {it * nodes(d)}")
    lines.append(f"long lived tree of depth {max_d}\t check: {nodes(max_d)}")
    return ("\n".join(lines) + "\n").encode()
