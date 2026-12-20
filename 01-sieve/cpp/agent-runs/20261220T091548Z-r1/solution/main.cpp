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
#include <cstring>
#include <span>

namespace sieve_detail {

// Segmented, odd-only, bit-packed sieve. Bit i of the global bit array stands for the odd number 2*i + 1.
// A set bit means "prime candidate"; sieving clears bits.
using Word = std::uint64_t;
inline constexpr std::size_t kWordBits = 64;
inline constexpr std::size_t kSegmentWords = 4096;  // 32 KiB: fits in L1 data cache.

// Multiples of these primes are removed by copying a precomputed periodic pattern instead of crossing off.
inline constexpr std::array<std::uint32_t, 5> kPresievePrimes{3, 5, 7, 11, 13};
// In bit-index space each presieve prime p has period p, so the pattern repeats every 3*5*7*11*13 bits;
// a pattern of that many *words* is therefore periodic and word-aligned.
inline constexpr std::size_t kPatternWords = 3 * 5 * 7 * 11 * 13;

std::size_t isqrt(std::size_t n) {
    auto r = static_cast<std::size_t>(std::sqrt(static_cast<double>(n)));
    while (r * r > n) --r;
    while ((r + 1) * (r + 1) <= n) ++r;
    return r;
}

constexpr void clear_bit(std::span<Word> words, std::size_t i) {
    words[i / kWordBits] &= ~(Word{1} << (i % kWordBits));
}

// Odd primes in [3, limit] using a plain byte sieve; limit is at most ~31623 here.
std::vector<std::uint32_t> odd_primes_up_to(std::size_t limit) {
    std::vector<std::uint32_t> primes;
    if (limit < 3) return primes;
    std::vector<bool> composite(limit + 1, false);
    for (std::size_t p = 3; p <= limit; p += 2) {
        if (composite[p]) continue;
        primes.push_back(static_cast<std::uint32_t>(p));
        for (std::size_t m = p * p; m <= limit; m += 2 * p) composite[m] = true;
    }
    return primes;
}

std::vector<Word> build_presieve_pattern() {
    std::vector<Word> pattern(kPatternWords, ~Word{0});
    for (const std::uint32_t p : kPresievePrimes) {
        // Odd multiples of p (p, 3p, 5p, ...) sit at bit indices (p-1)/2 + k*p.
        for (std::size_t i = (p - 1) / 2; i < kPatternWords * kWordBits; i += p) clear_bit(pattern, i);
    }
    return pattern;
}

struct SievingPrime {
    std::uint32_t step;  // the prime p; consecutive odd multiples are p bit-indices apart
    std::uint32_t next;  // global bit index of the next odd multiple still to be crossed off
};

}  // namespace sieve_detail

// Count the primes p <= n and find the largest one. Return {count, largest}.
std::pair<std::size_t, std::size_t> sieve(std::size_t n) {
    using namespace sieve_detail;
    if (n < 2) return {0, 0};
    if (n < 3) return {1, 2};

    const std::size_t total_bits = (n - 1) / 2 + 1;  // odd numbers 1, 3, ..., <= n
    const std::size_t total_words = (total_bits + kWordBits - 1) / kWordBits;

    const std::vector<Word> pattern = build_presieve_pattern();

    std::vector<SievingPrime> sieving_primes;
    for (const std::uint32_t p : odd_primes_up_to(isqrt(n))) {
        if (p <= kPresievePrimes.back()) continue;
        sieving_primes.push_back({p, static_cast<std::uint32_t>((std::size_t{p} * p - 1) / 2)});
    }

    std::size_t count = 1;  // the prime 2
    std::size_t largest = 2;
    std::vector<Word> buffer(kSegmentWords);

    for (std::size_t seg_word = 0; seg_word < total_words; seg_word += kSegmentWords) {
        const std::size_t num_words = std::min(kSegmentWords, total_words - seg_word);
        const std::span<Word> segment(buffer.data(), num_words);

        // Pre-sieve: tile the periodic pattern into the segment.
        for (std::size_t filled = 0, offset = seg_word % kPatternWords; filled < num_words; offset = 0) {
            const std::size_t chunk = std::min(num_words - filled, kPatternWords - offset);
            std::memcpy(segment.data() + filled, pattern.data() + offset, chunk * sizeof(Word));
            filled += chunk;
        }
        if (seg_word == 0) {
            segment[0] &= ~Word{1};  // 1 is not prime
            for (const std::uint32_t p : kPresievePrimes) segment[0] |= Word{1} << ((p - 1) / 2);
        }

        // Cross off odd multiples of the remaining sieving primes.
        const std::size_t seg_lo = seg_word * kWordBits;
        const std::size_t seg_hi = seg_lo + num_words * kWordBits;
        for (SievingPrime& sp : sieving_primes) {
            std::size_t j = sp.next;
            const std::size_t step = sp.step;
            for (; j < seg_hi; j += step) clear_bit(segment, j - seg_lo);
            sp.next = static_cast<std::uint32_t>(j);
        }

        // Drop bits past n in the final word.
        if (seg_word + num_words == total_words) {
            if (const std::size_t tail = total_bits % kWordBits; tail != 0) segment.back() &= (Word{1} << tail) - 1;
        }

        for (const Word w : segment) count += static_cast<std::size_t>(std::popcount(w));

        for (std::size_t k = num_words; k-- > 0;) {
            if (segment[k] != 0) {
                const std::size_t bit = (seg_word + k) * kWordBits + (kWordBits - 1 - std::countl_zero(segment[k]));
                largest = 2 * bit + 1;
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
