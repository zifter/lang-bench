// N-body: simulate the Jovian planets around the Sun with a symplectic integrator.
#include <utility>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <numbers>

// BEGIN ALGORITHM
#include <array>
#include <cstddef>
#include <iterator>
// Initial conditions (Benchmarks Game): x, y, z in AU; vx, vy, vz in AU/day (multiply by kDaysPerYear);
// mass in solar masses (multiply by kSolarMass). The Sun is at rest at the origin with mass 1.
constexpr double kPi = 3.141592653589793;
constexpr double kSolarMass = 4 * kPi * kPi;
constexpr double kDaysPerYear = 365.24;
constexpr double kPlanets[4][7] = {
    {4.84143144246472090e+00, -1.16032004402742839e+00, -1.03622044471123109e-01, 1.66007664274403694e-03, 7.69901118419740425e-03, -6.90460016972063023e-05, 9.54791938424326609e-04},   // Jupiter
    {8.34336671824457987e+00, 4.12479856412430479e+00, -4.03523417114321381e-01, -2.76742510726862411e-03, 4.99852801234917238e-03, 2.30417297573763929e-05, 2.85885980666130812e-04},   // Saturn
    {1.28943695621391310e+01, -1.51111514016986312e+01, -2.23307578892655734e-01, 2.96460137564761618e-03, 2.37847173959480950e-03, -2.96589568540237556e-05, 4.36624404335156298e-05},  // Uranus
    {1.53796971148509165e+01, -2.59193146099879641e+01, 1.79258772950371181e-01, 2.68067772490389322e-03, 1.62824170038242295e-03, -9.51592254519715870e-05, 5.15138902046611451e-05},   // Neptune
};

// Set up the system, offset the Sun's momentum, and return the energy before and after `steps` steps of dt = 0.01.
namespace {

constexpr std::size_t kBodies = 5;  // the Sun + four planets
constexpr std::size_t kPairs = kBodies * (kBodies - 1) / 2;
constexpr double kDt = 0.01;

// Structure-of-arrays layout so the pairwise loops vectorize well.
struct System {
    std::array<double, kBodies> x{}, y{}, z{};
    std::array<double, kBodies> vx{}, vy{}, vz{};
    std::array<double, kBodies> mass{};
};

constexpr auto kPairIndex = [] {
    std::array<std::pair<std::size_t, std::size_t>, kPairs> idx{};
    std::size_t k = 0;
    for (std::size_t i = 0; i < kBodies; ++i)
        for (std::size_t j = i + 1; j < kBodies; ++j) idx[k++] = {i, j};
    return idx;
}();

System make_system() {
    System s;
    s.mass[0] = kSolarMass;  // the Sun, at rest at the origin
    for (std::size_t i = 0; i < std::size(kPlanets); ++i) {
        const auto& p = kPlanets[i];
        const std::size_t b = i + 1;
        s.x[b] = p[0];
        s.y[b] = p[1];
        s.z[b] = p[2];
        s.vx[b] = p[3] * kDaysPerYear;
        s.vy[b] = p[4] * kDaysPerYear;
        s.vz[b] = p[5] * kDaysPerYear;
        s.mass[b] = p[6] * kSolarMass;
    }
    return s;
}

void offset_momentum(System& s) {
    double px = 0, py = 0, pz = 0;
    for (std::size_t i = 0; i < kBodies; ++i) {
        px += s.vx[i] * s.mass[i];
        py += s.vy[i] * s.mass[i];
        pz += s.vz[i] * s.mass[i];
    }
    s.vx[0] = -px / kSolarMass;
    s.vy[0] = -py / kSolarMass;
    s.vz[0] = -pz / kSolarMass;
}

double energy(const System& s) {
    double e = 0;
    for (std::size_t i = 0; i < kBodies; ++i) {
        e += 0.5 * s.mass[i] * (s.vx[i] * s.vx[i] + s.vy[i] * s.vy[i] + s.vz[i] * s.vz[i]);
        for (std::size_t j = i + 1; j < kBodies; ++j) {
            const double dx = s.x[i] - s.x[j];
            const double dy = s.y[i] - s.y[j];
            const double dz = s.z[i] - s.z[j];
            e -= s.mass[i] * s.mass[j] / std::sqrt(dx * dx + dy * dy + dz * dz);
        }
    }
    return e;
}

// One symplectic Euler step: update all velocities from pairwise forces, then all positions.
inline void advance(System& s) {
    std::array<double, kPairs> dx, dy, dz, mag;
    for (std::size_t k = 0; k < kPairs; ++k) {
        const auto [i, j] = kPairIndex[k];
        dx[k] = s.x[i] - s.x[j];
        dy[k] = s.y[i] - s.y[j];
        dz[k] = s.z[i] - s.z[j];
    }
    for (std::size_t k = 0; k < kPairs; ++k) {
        const double d2 = dx[k] * dx[k] + dy[k] * dy[k] + dz[k] * dz[k];
        mag[k] = kDt / (d2 * std::sqrt(d2));
    }
    for (std::size_t k = 0; k < kPairs; ++k) {
        const auto [i, j] = kPairIndex[k];
        const double mi = s.mass[i] * mag[k];
        const double mj = s.mass[j] * mag[k];
        s.vx[i] -= dx[k] * mj;
        s.vy[i] -= dy[k] * mj;
        s.vz[i] -= dz[k] * mj;
        s.vx[j] += dx[k] * mi;
        s.vy[j] += dy[k] * mi;
        s.vz[j] += dz[k] * mi;
    }
    for (std::size_t i = 0; i < kBodies; ++i) {
        s.x[i] += kDt * s.vx[i];
        s.y[i] += kDt * s.vy[i];
        s.z[i] += kDt * s.vz[i];
    }
}

}  // namespace

std::pair<double, double> simulate(long steps) {
    System s = make_system();
    offset_momentum(s);
    const double before = energy(s);
    for (long n = 0; n < steps; ++n) advance(s);
    return {before, energy(s)};
}
// END ALGORITHM

int main(int argc, char** argv) {
    long steps = 0;
    std::ifstream(argv[1]) >> steps;

    auto start = std::chrono::steady_clock::now();
    const auto [before, after] = simulate(steps);
    auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now() - start).count();

    std::printf("%.9f\n%.9f\n", before, after);
    std::fprintf(stderr, "time_ns=%lld\n", static_cast<long long>(ns));
}
