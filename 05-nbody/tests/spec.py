r"""Simulate the four Jovian planets around the Sun (the Benchmarks Game task).

Input: a text file with one integer n, the number of steps (0 <= n). Use the Benchmarks Game initial
conditions (positions in AU, velocities in AU/day times 365.24, masses in solar masses times 4*pi^2),
offset the Sun's momentum, then print the total energy with 9 decimals, advance n steps of dt = 0.01, and
print the energy again. Output: two lines, "%.9f". The judge compares numerically with tolerance 1e-8,
since rounding differs between compilers."""

SIZES = {"S": 100_000, "M": 1_000_000, "L": 5_000_000}
KNOWN = {0: "-0.169075164\n-0.169075164\n", 1000: "-0.169075164\n-0.169087605\n",
         1_000_000: "-0.169075164\n-0.169086185\n", 5_000_000: "-0.169075164\n-0.169083134\n",
         50_000_000: "-0.169075164\n-0.169059907\n"}
TOLERANCE = 1e-8


def bench_input(size):
    return f"{size}\n".encode()


def public_cases():
    return {f"n{n}": f"{n}\n".encode() for n in (0, 1, 10, 1000)}


def hidden_cases(seed):
    return {"n12345": b"12345\n"}


def reference(inp: bytes) -> bytes:
    n = int(inp)
    if n in KNOWN:
        return KNOWN[n].encode()
    from math import pi, sqrt
    sm, dpy = 4 * pi * pi, 365.24
    b = [[0, 0, 0, 0, 0, 0, sm],
         [4.84143144246472090e+00, -1.16032004402742839e+00, -1.03622044471123109e-01, 1.66007664274403694e-03 * dpy, 7.69901118419740425e-03 * dpy, -6.90460016972063023e-05 * dpy, 9.54791938424326609e-04 * sm],
         [8.34336671824457987e+00, 4.12479856412430479e+00, -4.03523417114321381e-01, -2.76742510726862411e-03 * dpy, 4.99852801234917238e-03 * dpy, 2.30417297573763929e-05 * dpy, 2.85885980666130812e-04 * sm],
         [1.28943695621391310e+01, -1.51111514016986312e+01, -2.23307578892655734e-01, 2.96460137564761618e-03 * dpy, 2.37847173959480950e-03 * dpy, -2.96589568540237556e-05 * dpy, 4.36624404335156298e-05 * sm],
         [1.53796971148509165e+01, -2.59193146099879641e+01, 1.79258772950371181e-01, 2.68067772490389322e-03 * dpy, 1.62824170038242295e-03 * dpy, -9.51592254519715870e-05 * dpy, 5.15138902046611451e-05 * sm]]
    for k in (3, 4, 5):
        b[0][k] = -sum(x[k] * x[6] for x in b) / sm

    def energy():
        e = 0.0
        for i in range(5):
            e += 0.5 * b[i][6] * (b[i][3] ** 2 + b[i][4] ** 2 + b[i][5] ** 2)
            for j in range(i + 1, 5):
                e -= b[i][6] * b[j][6] / sqrt(sum((b[i][k] - b[j][k]) ** 2 for k in range(3)))
        return e
    out = [f"{energy():.9f}"]
    for _ in range(n):
        for i in range(5):
            for j in range(i + 1, 5):
                d = [b[i][k] - b[j][k] for k in range(3)]
                d2 = d[0] ** 2 + d[1] ** 2 + d[2] ** 2
                mag = 0.01 / (d2 * sqrt(d2))
                for k in range(3):
                    b[i][3 + k] -= d[k] * b[j][6] * mag
                    b[j][3 + k] += d[k] * b[i][6] * mag
        for x in b:
            for k in range(3):
                x[k] += 0.01 * x[3 + k]
    out.append(f"{energy():.9f}")
    return ("\n".join(out) + "\n").encode()


def matches(expected: bytes, got: bytes) -> bool:
    try:
        e, g = expected.decode().split(), got.decode().split()
        return len(e) == len(g) == 2 and got.endswith(b"\n") and all(abs(float(a) - float(c)) <= TOLERANCE for a, c in zip(e, g))
    except (UnicodeDecodeError, ValueError):
        return False
