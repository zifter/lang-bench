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

# A body is ([x, y, z], [vx, vy, vz], mass); the position and velocity lists are mutated in place.
Body = tuple[list[float], list[float], float]


def make_bodies() -> list[Body]:
    """Return the Sun followed by the four planets, in simulation units."""
    bodies: list[Body] = [([0.0, 0.0, 0.0], [0.0, 0.0, 0.0], SOLAR_MASS)]
    for x, y, z, vx, vy, vz, m in PLANETS:
        bodies.append((
            [x, y, z],
            [vx * DAYS_PER_YEAR, vy * DAYS_PER_YEAR, vz * DAYS_PER_YEAR],
            m * SOLAR_MASS,
        ))
    return bodies


def offset_momentum(bodies: list[Body]) -> None:
    """Give the Sun a velocity so that the total momentum of the system is zero."""
    px = py = pz = 0.0
    for _, (vx, vy, vz), m in bodies:
        px += vx * m
        py += vy * m
        pz += vz * m
    _, sun_v, sun_m = bodies[0]
    sun_v[0] = -px / sun_m
    sun_v[1] = -py / sun_m
    sun_v[2] = -pz / sun_m


def energy(bodies: list[Body]) -> float:
    """Total kinetic plus potential energy of the system."""
    e = 0.0
    for i, ((x1, y1, z1), (vx, vy, vz), m1) in enumerate(bodies):
        e += 0.5 * m1 * (vx * vx + vy * vy + vz * vz)
        for (x2, y2, z2), _, m2 in bodies[i + 1:]:
            dx = x1 - x2
            dy = y1 - y2
            dz = z1 - z2
            e -= m1 * m2 / math.sqrt(dx * dx + dy * dy + dz * dz)
    return e


def advance(bodies: list[Body], steps: int) -> None:
    """Advance the system by steps steps of DT with the symplectic Euler scheme."""
    pairs = [
        (r1, v1, m1, r2, v2, m2)
        for i, (r1, v1, m1) in enumerate(bodies)
        for r2, v2, m2 in bodies[i + 1:]
    ]
    dt = DT
    sqrt = math.sqrt
    for _ in range(steps):
        for r1, v1, m1, r2, v2, m2 in pairs:
            x1, y1, z1 = r1
            x2, y2, z2 = r2
            dx = x1 - x2
            dy = y1 - y2
            dz = z1 - z2
            d2 = dx * dx + dy * dy + dz * dz
            mag = dt / (d2 * sqrt(d2))
            m2mag = m2 * mag
            m1mag = m1 * mag
            v1[0] -= dx * m2mag
            v1[1] -= dy * m2mag
            v1[2] -= dz * m2mag
            v2[0] += dx * m1mag
            v2[1] += dy * m1mag
            v2[2] += dz * m1mag
        for r, (vx, vy, vz), _ in bodies:
            r[0] += dt * vx
            r[1] += dt * vy
            r[2] += dt * vz


def simulate(steps: int) -> tuple[float, float]:
    """Set up the system, offset the Sun's momentum, and return the energy before and after steps steps of dt = 0.01."""
    bodies = make_bodies()
    offset_momentum(bodies)
    before = energy(bodies)
    advance(bodies, steps)
    return before, energy(bodies)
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
