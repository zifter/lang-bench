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


def simulate(steps: int) -> tuple[float, float]:
    """Set up the system, offset the Sun's momentum, and return the energy before and after steps steps of dt = 0.01."""
    raise NotImplementedError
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
