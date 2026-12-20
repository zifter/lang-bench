// Sieve of Eratosthenes: count the primes up to N and find the largest one.
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <utility>
#include <vector>

// BEGIN ALGORITHM
// Segmented, odd-only Sieve of Eratosthenes.
//
// Index i in the sieve stands for the odd number 2*i + 1. Each segment is a cache-sized byte array
// (1 = prime candidate). A segment starts as a copy of a precomputed pattern in which the multiples of
// the small primes 3, 5, 7, 11 and 13 are already cleared; the remaining primes up to sqrt(n) then
// cross off their multiples, each resuming where it stopped in the previous segment.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstring>

namespace {

constexpr std::size_t kSegmentBytes = std::size_t{1} << 16;
constexpr std::array<std::uint32_t, 5> kPresievePrimes{3, 5, 7, 11, 13};
constexpr std::size_t kPatternPeriod = 3 * 5 * 7 * 11 * 13;  // period of the pattern in index space

std::size_t isqrt(std::size_t n) {
    auto r = static_cast<std::size_t>(std::sqrt(static_cast<double>(n)));
    while (r * r > n) --r;
    while ((r + 1) * (r + 1) <= n) ++r;
    return r;
}

// Odd primes up to limit, by a plain odd-only sieve.
std::vector<std::uint32_t> odd_primes_up_to(std::size_t limit) {
    std::vector<std::uint32_t> primes;
    if (limit < 3) return primes;
    const std::size_t last = (limit - 1) / 2;  // indices 1..last stand for 3, 5, ..., limit
    std::vector<bool> composite(last + 1, false);
    for (std::size_t i = 1; i <= last; ++i) {
        if (composite[i]) continue;
        const std::size_t p = 2 * i + 1;
        primes.push_back(static_cast<std::uint32_t>(p));
        for (std::size_t j = (p * p) / 2; j <= last; j += p) composite[j] = true;
    }
    return primes;
}

// Presieve pattern of length kPatternPeriod + kSegmentBytes, so any segment is initialised by one copy.
std::vector<std::uint8_t> make_presieve_pattern() {
    std::vector<std::uint8_t> pattern(kPatternPeriod + kSegmentBytes, 1);
    for (const std::uint32_t p : kPresievePrimes)
        for (std::size_t j = p / 2; j < pattern.size(); j += p) pattern[j] = 0;
    return pattern;
}

}  // namespace

// Count the primes p <= n and find the largest one. Return {count, largest}.
std::pair<std::size_t, std::size_t> sieve(std::size_t n) {
    if (n < 2) return {0, 0};
    if (n == 2) return {1, 2};

    const std::size_t total = (n + 1) / 2;  // indices 0..total-1 stand for the odd numbers 1..n
    const std::vector<std::uint8_t> pattern = make_presieve_pattern();

    // Sieving primes beyond the presieved ones, each with the next index it has to cross off.
    struct SievingPrime {
        std::size_t prime;
        std::size_t next;
    };
    std::vector<SievingPrime> sieving;
    for (const std::uint32_t p : odd_primes_up_to(isqrt(n)))
        if (p > kPresievePrimes.back()) sieving.push_back({p, (std::size_t{p} * p) / 2});

    std::vector<std::uint8_t> segment(kSegmentBytes);
    std::uint8_t* const seg = segment.data();
    std::size_t count = 1;  // the prime 2
    std::size_t largest = 2;

    for (std::size_t low = 0; low < total; low += kSegmentBytes) {
        const std::size_t len = std::min(kSegmentBytes, total - low);
        std::memcpy(seg, pattern.data() + low % kPatternPeriod, len);

        if (low == 0) {
            seg[0] = 0;  // 1 is not prime
            for (const std::uint32_t p : kPresievePrimes)
                if (p / 2 < len) seg[p / 2] = 1;  // the presieve cleared these primes themselves
        }

        // Invariant: s.next >= low, since it was left at or beyond the end of the previous segment.
        for (SievingPrime& s : sieving) {
            std::size_t j = s.next - low;
            if (j >= len) continue;
            const std::size_t p = s.prime;
            for (; j < len; j += p) seg[j] = 0;
            s.next = low + j;
        }

        count += static_cast<std::size_t>(std::count(seg, seg + len, std::uint8_t{1}));
        for (std::size_t i = len; i-- > 0;) {
            if (seg[i]) {
                largest = 2 * (low + i) + 1;
                break;
            }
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
