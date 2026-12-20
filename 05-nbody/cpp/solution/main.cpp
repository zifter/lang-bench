// N-body: simulate the Jovian planets around the Sun with a symplectic integrator.
#include <array>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <numbers>

// BEGIN ALGORITHM
constexpr double kPi = std::numbers::pi;
constexpr double kSolarMass = 4 * kPi * kPi;
constexpr double kDaysPerYear = 365.24;

struct Body {
    double x, y, z, vx, vy, vz, mass;
};

using System = std::array<Body, 5>;

System initial_system() {
    System bodies{{
        {0, 0, 0, 0, 0, 0, kSolarMass},  // Sun
        {4.84143144246472090e+00, -1.16032004402742839e+00, -1.03622044471123109e-01,  // Jupiter
         1.66007664274403694e-03 * kDaysPerYear, 7.69901118419740425e-03 * kDaysPerYear,
         -6.90460016972063023e-05 * kDaysPerYear, 9.54791938424326609e-04 * kSolarMass},
        {8.34336671824457987e+00, 4.12479856412430479e+00, -4.03523417114321381e-01,  // Saturn
         -2.76742510726862411e-03 * kDaysPerYear, 4.99852801234917238e-03 * kDaysPerYear,
         2.30417297573763929e-05 * kDaysPerYear, 2.85885980666130812e-04 * kSolarMass},
        {1.28943695621391310e+01, -1.51111514016986312e+01, -2.23307578892655734e-01,  // Uranus
         2.96460137564761618e-03 * kDaysPerYear, 2.37847173959480950e-03 * kDaysPerYear,
         -2.96589568540237556e-05 * kDaysPerYear, 4.36624404335156298e-05 * kSolarMass},
        {1.53796971148509165e+01, -2.59193146099879641e+01, 1.79258772950371181e-01,  // Neptune
         2.68067772490389322e-03 * kDaysPerYear, 1.62824170038242295e-03 * kDaysPerYear,
         -9.51592254519715870e-05 * kDaysPerYear, 5.15138902046611451e-05 * kSolarMass},
    }};
    double px = 0, py = 0, pz = 0;
    for (const Body& b : bodies) {
        px += b.vx * b.mass;
        py += b.vy * b.mass;
        pz += b.vz * b.mass;
    }
    bodies[0].vx = -px / kSolarMass;
    bodies[0].vy = -py / kSolarMass;
    bodies[0].vz = -pz / kSolarMass;
    return bodies;
}

void advance(System& bodies, double dt) {
    for (std::size_t i = 0; i < bodies.size(); ++i) {
        Body& a = bodies[i];
        for (std::size_t j = i + 1; j < bodies.size(); ++j) {
            Body& b = bodies[j];
            const double dx = a.x - b.x, dy = a.y - b.y, dz = a.z - b.z;
            const double d2 = dx * dx + dy * dy + dz * dz;
            const double mag = dt / (d2 * std::sqrt(d2));
            a.vx -= dx * b.mass * mag;
            a.vy -= dy * b.mass * mag;
            a.vz -= dz * b.mass * mag;
            b.vx += dx * a.mass * mag;
            b.vy += dy * a.mass * mag;
            b.vz += dz * a.mass * mag;
        }
    }
    for (Body& b : bodies) {
        b.x += dt * b.vx;
        b.y += dt * b.vy;
        b.z += dt * b.vz;
    }
}

double energy(const System& bodies) {
    double e = 0;
    for (std::size_t i = 0; i < bodies.size(); ++i) {
        const Body& a = bodies[i];
        e += 0.5 * a.mass * (a.vx * a.vx + a.vy * a.vy + a.vz * a.vz);
        for (std::size_t j = i + 1; j < bodies.size(); ++j) {
            const Body& b = bodies[j];
            const double dx = a.x - b.x, dy = a.y - b.y, dz = a.z - b.z;
            e -= a.mass * b.mass / std::sqrt(dx * dx + dy * dy + dz * dz);
        }
    }
    return e;
}

// END ALGORITHM

int main(int argc, char** argv) {
    long steps = 0;
    std::ifstream(argv[1]) >> steps;

    auto start = std::chrono::steady_clock::now();
    System bodies = initial_system();
    const double before = energy(bodies);
    for (long i = 0; i < steps; ++i) advance(bodies, 0.01);
    const double after = energy(bodies);
    auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now() - start).count();

    std::printf("%.9f\n%.9f\n", before, after);
    std::fprintf(stderr, "time_ns=%lld\n", static_cast<long long>(ns));
}
