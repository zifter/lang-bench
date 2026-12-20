// N-body: simulate the Jovian planets around the Sun with a symplectic integrator.
#include <utility>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <numbers>

// BEGIN ALGORITHM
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
std::pair<double, double> simulate(long steps) {
    // TODO: implement
    return {0, 0};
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
