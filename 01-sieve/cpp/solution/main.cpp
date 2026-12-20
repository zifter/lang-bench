// Sieve of Eratosthenes: count the primes up to N and find the largest one.
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <utility>
#include <vector>

// BEGIN ALGORITHM
std::pair<std::size_t, std::size_t> sieve(std::size_t n) {
    std::vector<std::uint8_t> composite(n + 1, 0);
    for (std::size_t p = 2; p * p <= n; ++p) {
        if (composite[p]) continue;
        for (std::size_t m = p * p; m <= n; m += p) composite[m] = 1;
    }
    std::size_t count = 0, largest = 0;
    for (std::size_t i = 2; i <= n; ++i) {
        if (!composite[i]) {
            ++count;
            largest = i;
        }
    }
    return {count, largest};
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
