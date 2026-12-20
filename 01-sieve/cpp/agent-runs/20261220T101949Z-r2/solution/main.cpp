// Sieve of Eratosthenes: count the primes up to N and find the largest one.
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <utility>
#include <vector>

// BEGIN ALGORITHM
#include <algorithm>
#include <array>
#include <bit>
#include <cmath>

namespace {

// Odd-only segmented sieve: bit i stands for the odd number 2*i + 1.
constexpr std::size_t kSegmentBits = std::size_t{1} << 18;  // 32 KiB per segment, sized for L1 cache.
constexpr std::size_t kSegmentWords = kSegmentBits / 64;

// The smallest odd primes are removed by copying a precomputed periodic pattern
// instead of being struck one bit at a time.
constexpr std::array<std::uint32_t, 5> kPresievePrimes{3, 5, 7, 11, 13};
constexpr std::size_t kPresievePeriod = 3 * 5 * 7 * 11 * 13;  // in bit indices

std::uint64_t isqrt(std::uint64_t n) {
    auto r = static_cast<std::uint64_t>(std::sqrt(static_cast<double>(n)));
    while (r * r > n) --r;
    while ((r + 1) * (r + 1) <= n) ++r;
    return r;
}

// All odd primes <= limit, via a simple byte sieve over odd numbers.
std::vector<std::uint32_t> odd_primes_up_to(std::uint32_t limit) {
    std::vector<std::uint32_t> primes;
    if (limit < 3) return primes;
    const std::size_t size = (limit - 1) / 2 + 1;
    std::vector<std::uint8_t> composite(size, 0);
    for (std::size_t i = 1; i < size; ++i) {
        if (composite[i]) continue;
        const std::size_t p = 2 * i + 1;
        primes.push_back(static_cast<std::uint32_t>(p));
        for (std::size_t j = (p * p - 1) / 2; j < size; j += p) composite[j] = 1;
    }
    return primes;
}

// Bit pattern with multiples of kPresievePrimes cleared, long enough that a whole segment
// can be read starting at any offset within one period.
class Presieve {
public:
    Presieve() : words_((kPresievePeriod + kSegmentBits + 128) / 64, ~std::uint64_t{0}) {
        const std::size_t bits = words_.size() * 64;
        for (const std::uint64_t p : kPresievePrimes) {
            // 2i+1 is divisible by p exactly when i ≡ (p-1)/2 (mod p).
            for (std::size_t i = (p - 1) / 2; i < bits; i += p) words_[i / 64] &= ~(std::uint64_t{1} << (i % 64));
        }
    }

    // Write `count` words of the pattern beginning at absolute bit index `start` into dst.
    void fill(std::uint64_t* dst, std::size_t count, std::uint64_t start) const {
        const std::size_t offset = start % kPresievePeriod;
        const std::uint64_t* src = words_.data() + offset / 64;
        const unsigned shift = offset % 64;
        if (shift == 0) {
            std::copy_n(src, count, dst);
            return;
        }
        for (std::size_t k = 0; k < count; ++k) dst[k] = (src[k] >> shift) | (src[k + 1] << (64 - shift));
    }

private:
    std::vector<std::uint64_t> words_;
};

}  // namespace

// Count the primes p <= n and find the largest one. Return {count, largest}.
std::pair<std::size_t, std::size_t> sieve(std::size_t n) {
    if (n < 2) return {0, 0};
    if (n < kPresievePrimes.back() * kPresievePrimes.back()) {
        // Too small for the segmented path (the presieve would remove primes we must count).
        const auto primes = odd_primes_up_to(static_cast<std::uint32_t>(n));
        return {primes.size() + 1, primes.empty() ? 2 : primes.back()};
    }

    const std::uint64_t total_bits = (n - 1) / 2 + 1;  // odd numbers 1, 3, ..., <= n
    const std::vector<std::uint32_t> base = odd_primes_up_to(static_cast<std::uint32_t>(isqrt(n)));

    // The presieve clears the small primes themselves, so count them (and 2) up front.
    std::size_t count = 1 + kPresievePrimes.size();
    std::uint64_t largest = kPresievePrimes.back();

    // Remaining sieving primes, each with the next absolute bit index to strike.
    const auto first = std::upper_bound(base.begin(), base.end(), kPresievePrimes.back());
    const std::vector<std::uint32_t> primes(first, base.end());
    std::vector<std::uint64_t> next(primes.size());
    for (std::size_t k = 0; k < primes.size(); ++k) {
        const std::uint64_t p = primes[k];
        next[k] = (p * p - 1) / 2;
    }

    const Presieve presieve;
    std::vector<std::uint64_t> segment(kSegmentWords);
    std::uint64_t* const bits = segment.data();

    for (std::uint64_t low = 0; low < total_bits; low += kSegmentBits) {
        const std::uint64_t high = std::min<std::uint64_t>(low + kSegmentBits, total_bits);
        const std::uint64_t seg_bits = high - low;
        const std::size_t words = (seg_bits + 63) / 64;

        presieve.fill(bits, words, low);
        if (low == 0) bits[0] &= ~std::uint64_t{1};  // 1 is not prime

        for (std::size_t k = 0; k < primes.size(); ++k) {
            std::uint64_t j = next[k];
            if (j >= high) continue;
            const std::uint64_t p = primes[k];
            for (j -= low; j < seg_bits; j += p) bits[j >> 6] &= ~(std::uint64_t{1} << (j & 63));
            next[k] = low + j;
        }

        if (const unsigned tail = seg_bits % 64; tail != 0) bits[words - 1] &= (std::uint64_t{1} << tail) - 1;

        for (std::size_t w = 0; w < words; ++w) count += static_cast<std::size_t>(std::popcount(bits[w]));
        for (std::size_t w = words; w-- > 0;) {
            if (bits[w] != 0) {
                const std::uint64_t i = low + w * 64 + 63 - static_cast<unsigned>(std::countl_zero(bits[w]));
                largest = 2 * i + 1;
                break;
            }
        }
    }
    return {count, static_cast<std::size_t>(largest)};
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
