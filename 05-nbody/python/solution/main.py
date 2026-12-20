"""N-body: simulate the Jovian planets around the Sun with a symplectic integrator."""
import sys
import time
from itertools import combinations
from math import pi, sqrt

# BEGIN ALGORITHM
SOLAR_MASS = 4 * pi * pi
DAYS_PER_YEAR = 365.24


def initial_system() -> list[list[float]]:
    # each body is [x, y, z, vx, vy, vz, mass]: lists are mutable and fast to index
    planets = [
        (4.84143144246472090e00, -1.16032004402742839e00, -1.03622044471123109e-01,
         1.66007664274403694e-03, 7.69901118419740425e-03, -6.90460016972063023e-05, 9.54791938424326609e-04),
        (8.34336671824457987e00, 4.12479856412430479e00, -4.03523417114321381e-01,
         -2.76742510726862411e-03, 4.99852801234917238e-03, 2.30417297573763929e-05, 2.85885980666130812e-04),
        (1.28943695621391310e01, -1.51111514016986312e01, -2.23307578892655734e-01,
         2.96460137564761618e-03, 2.37847173959480950e-03, -2.96589568540237556e-05, 4.36624404335156298e-05),
        (1.53796971148509165e01, -2.59193146099879641e01, 1.79258772950371181e-01,
         2.68067772490389322e-03, 1.62824170038242295e-03, -9.51592254519715870e-05, 5.15138902046611451e-05),
    ]
    bodies = [[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, SOLAR_MASS]]
    for x, y, z, vx, vy, vz, m in planets:
        bodies.append([x, y, z, vx * DAYS_PER_YEAR, vy * DAYS_PER_YEAR, vz * DAYS_PER_YEAR, m * SOLAR_MASS])
    for axis in (3, 4, 5):
        bodies[0][axis] = -sum(b[axis] * b[6] for b in bodies) / SOLAR_MASS
    return bodies


def advance(bodies, pairs, steps: int, dt: float) -> None:
    for _ in range(steps):
        for a, b in pairs:
            dx, dy, dz = a[0] - b[0], a[1] - b[1], a[2] - b[2]
            d2 = dx * dx + dy * dy + dz * dz
            mag = dt / (d2 * sqrt(d2))
            bm, am = b[6] * mag, a[6] * mag
            a[3] -= dx * bm
            a[4] -= dy * bm
            a[5] -= dz * bm
            b[3] += dx * am
            b[4] += dy * am
            b[5] += dz * am
        for b in bodies:
            b[0] += dt * b[3]
            b[1] += dt * b[4]
            b[2] += dt * b[5]


def energy(bodies, pairs) -> float:
    e = sum(0.5 * b[6] * (b[3] ** 2 + b[4] ** 2 + b[5] ** 2) for b in bodies)
    for a, b in pairs:
        e -= a[6] * b[6] / sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)
    return e


# END ALGORITHM


def main() -> None:
    with open(sys.argv[1]) as f:
        steps = int(f.read())

    start = time.perf_counter_ns()
    bodies = initial_system()
    pairs = list(combinations(bodies, 2))
    before = energy(bodies, pairs)
    advance(bodies, pairs, steps, 0.01)
    after = energy(bodies, pairs)
    elapsed = time.perf_counter_ns() - start

    print(f"{before:.9f}\n{after:.9f}")
    print(f"time_ns={elapsed}", file=sys.stderr)


main()
