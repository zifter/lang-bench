"""N-body: simulate the Jovian planets around the Sun with a symplectic integrator."""
import sys
import time
import math

# BEGIN ALGORITHM
# Initial conditions (Benchmarks Game): x, y, z in AU; vx, vy, vz in AU/day (multiply by DAYS_PER_YEAR);
# mass in solar masses (multiply by SOLAR_MASS). The Sun is at rest at the origin with mass 1.
SOLAR_MASS = 4 * math.pi * math.pi
DAYS_PER_YEAR = 365.24
PLANETS = (
    (4.84143144246472090e+00, -1.16032004402742839e+00, -1.03622044471123109e-01, 1.66007664274403694e-03, 7.69901118419740425e-03, -6.90460016972063023e-05, 9.54791938424326609e-04),  # Jupiter
    (8.34336671824457987e+00, 4.12479856412430479e+00, -4.03523417114321381e-01, -2.76742510726862411e-03, 4.99852801234917238e-03, 2.30417297573763929e-05, 2.85885980666130812e-04),  # Saturn
    (1.28943695621391310e+01, -1.51111514016986312e+01, -2.23307578892655734e-01, 2.96460137564761618e-03, 2.37847173959480950e-03, -2.96589568540237556e-05, 4.36624404335156298e-05),  # Uranus
    (1.53796971148509165e+01, -2.59193146099879641e+01, 1.79258772950371181e-01, 2.68067772490389322e-03, 1.62824170038242295e-03, -9.51592254519715870e-05, 5.15138902046611451e-05),  # Neptune
)


DT = 0.01


def _make_bodies() -> list[list[float]]:
    """Return mutable bodies [x, y, z, vx, vy, vz, mass] with the Sun first."""
    bodies = [[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, SOLAR_MASS]]
    for x, y, z, vx, vy, vz, m in PLANETS:
        bodies.append([x, y, z, vx * DAYS_PER_YEAR, vy * DAYS_PER_YEAR, vz * DAYS_PER_YEAR, m * SOLAR_MASS])
    return bodies


def _offset_momentum(bodies: list[list[float]]) -> None:
    """Give the Sun the velocity that makes the system's total momentum zero."""
    px = py = pz = 0.0
    for _, _, _, vx, vy, vz, m in bodies:
        px += vx * m
        py += vy * m
        pz += vz * m
    sun = bodies[0]
    m = sun[6]
    sun[3] = -px / m
    sun[4] = -py / m
    sun[5] = -pz / m


def _energy(bodies: list[list[float]]) -> float:
    """Total kinetic plus potential energy of the system."""
    e = 0.0
    for i, (x1, y1, z1, vx, vy, vz, m1) in enumerate(bodies):
        e += 0.5 * m1 * (vx * vx + vy * vy + vz * vz)
        for x2, y2, z2, _, _, _, m2 in bodies[i + 1:]:
            dx = x1 - x2
            dy = y1 - y2
            dz = z1 - z2
            e -= m1 * m2 / math.sqrt(dx * dx + dy * dy + dz * dz)
    return e


def _advance(bodies: list[list[float]], steps: int) -> None:
    """Advance the system steps times with the symplectic Euler scheme of the Benchmarks Game."""
    # Body states are lists mutated in place; the pairs are built once so the hot loop
    # only unpacks into locals and does arithmetic.
    pairs = [(bodies[i], bodies[j]) for i in range(len(bodies)) for j in range(i + 1, len(bodies))]
    sqrt = math.sqrt
    dt = DT
    for _ in range(steps):
        for b1, b2 in pairs:
            x1, y1, z1, vx1, vy1, vz1, m1 = b1
            x2, y2, z2, vx2, vy2, vz2, m2 = b2
            dx = x1 - x2
            dy = y1 - y2
            dz = z1 - z2
            d2 = dx * dx + dy * dy + dz * dz
            mag = dt / (d2 * sqrt(d2))
            m2mag = m2 * mag
            m1mag = m1 * mag
            b1[3] = vx1 - dx * m2mag
            b1[4] = vy1 - dy * m2mag
            b1[5] = vz1 - dz * m2mag
            b2[3] = vx2 + dx * m1mag
            b2[4] = vy2 + dy * m1mag
            b2[5] = vz2 + dz * m1mag
        for b in bodies:
            b[0] += dt * b[3]
            b[1] += dt * b[4]
            b[2] += dt * b[5]


def simulate(steps: int) -> tuple[float, float]:
    """Set up the system, offset the Sun's momentum, and return the energy before and after steps steps of dt = 0.01."""
    bodies = _make_bodies()
    _offset_momentum(bodies)
    before = _energy(bodies)
    _advance(bodies, steps)
    return before, _energy(bodies)
# END ALGORITHM


def main() -> None:
    with open(sys.argv[1]) as f:
        steps = int(f.read())

    start = time.perf_counter_ns()
    before, after = simulate(steps)
    elapsed = time.perf_counter_ns() - start

    print(f"{before:.9f}\n{after:.9f}")
    print(f"time_ns={elapsed}", file=sys.stderr)


main()
