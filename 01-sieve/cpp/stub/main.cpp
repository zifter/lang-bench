// Sieve of Eratosthenes: count the primes up to N and find the largest one.
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <utility>
#include <vector>

// BEGIN ALGORITHM
// Count the primes p <= n and find the largest one. Return {count, largest}.
std::pair<std::size_t, std::size_t> sieve(std::size_t n) {
    // TODO: implement
    return {0, 0};
}
// END ALGORITHM

int main(int argc, char** argv) {
    std::size_t n = 0;
    std::ifstream(argv[1]) >> n;

    auto start = std::chrono::steady_clock::now();
    auto [count, largest] = sieve(n);
    auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now() - start).count();

    std::printf("%zu %zu\n", count, largest);
    std::fprintf(stderr, "time_ns=%lld\n", static_cast<long long>(ns));
}
