// k-nucleotide: count the k-mers of a DNA string with a hash map.
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <string>
#include <string_view>
#include <unordered_map>
#include <utility>
#include <vector>

// BEGIN ALGORITHM
#include <bit>

using Frequencies = std::vector<std::pair<std::string_view, std::uint32_t>>;

constexpr std::array<std::string_view, 5> kProbes = {"GGT", "GGTA", "GGTATT", "GGTATTTTAATT", "GGTATTTTAATTTATAGT"};

namespace {

// Each base packs into 2 bits; A < C < G < T numerically, so for a fixed k the packed key orders k-mers
// alphabetically. Up to 31 bases fit in a 64-bit key with the all-ones value left free as the empty marker.
constexpr std::size_t kMaxK = 31;
constexpr std::uint64_t kEmpty = ~std::uint64_t{0};

constexpr std::array<std::uint8_t, 256> kBaseCode = [] {
    std::array<std::uint8_t, 256> table{};
    table['A'] = 0;
    table['C'] = 1;
    table['G'] = 2;
    table['T'] = 3;
    return table;
}();

constexpr std::uint64_t keyMask(std::size_t k) { return (std::uint64_t{1} << (2 * k)) - 1; }

std::uint64_t packKmer(std::string_view kmer) {
    std::uint64_t key = 0;
    for (const char c : kmer) key = (key << 2) | kBaseCode[static_cast<unsigned char>(c)];
    return key;
}

// Open-addressing (linear probing) hash map from packed k-mer to its count and first position.
class KmerCounter {
public:
    struct Slot {
        std::uint64_t key;
        std::uint32_t count;
        std::uint32_t first;  // index in dna of the first occurrence
    };

    explicit KmerCounter(std::size_t expected) {
        std::size_t capacity = 16;
        while (capacity < expected * 2) capacity <<= 1;
        rehash(capacity);
    }

    void add(std::uint64_t key, std::uint32_t pos) {
        for (std::size_t i = indexOf(key);; i = (i + 1) & mask_) {
            Slot& s = slots_[i];
            if (s.key == key) {
                ++s.count;
                return;
            }
            if (s.key == kEmpty) {
                s = {key, 1, pos};
                if (++size_ * 2 > slots_.size()) rehash(slots_.size() * 2);
                return;
            }
        }
    }

    [[nodiscard]] std::uint32_t count(std::uint64_t key) const {
        for (std::size_t i = indexOf(key);; i = (i + 1) & mask_) {
            const Slot& s = slots_[i];
            if (s.key == key) return s.count;
            if (s.key == kEmpty) return 0;
        }
    }

    template <typename F>
    void forEach(F&& f) const {
        for (const Slot& s : slots_)
            if (s.key != kEmpty) f(s);
    }

    [[nodiscard]] std::size_t size() const { return size_; }

private:
    [[nodiscard]] std::size_t indexOf(std::uint64_t key) const {
        return static_cast<std::size_t>((key * 0x9E3779B97F4A7C15ull) >> shift_);
    }

    void rehash(std::size_t capacity) {
        std::vector<Slot> old = std::exchange(slots_, std::vector<Slot>(capacity, Slot{kEmpty, 0, 0}));
        mask_ = capacity - 1;
        shift_ = 64 - static_cast<unsigned>(std::countr_zero(capacity));
        for (const Slot& s : old) {
            if (s.key == kEmpty) continue;
            std::size_t i = indexOf(s.key);
            while (slots_[i].key != kEmpty) i = (i + 1) & mask_;
            slots_[i] = s;
        }
    }

    std::vector<Slot> slots_;
    std::size_t mask_ = 0;
    unsigned shift_ = 64;
    std::size_t size_ = 0;
};

// Count every k-mer of dna (dna.size() >= k, 1 <= k <= kMaxK).
KmerCounter countKmers(std::string_view dna, std::size_t k) {
    const std::size_t windows = dna.size() - k + 1;
    // Distinct k-mers are bounded by both 4^k and the number of windows; cap the up-front reservation.
    std::size_t expected = std::min<std::size_t>(windows, std::size_t{1} << 16);
    if (k < 8) expected = std::min<std::size_t>(expected, std::size_t{1} << (2 * k));
    KmerCounter counter(expected);

    const std::uint64_t mask = keyMask(k);
    std::uint64_t key = packKmer(dna.substr(0, k - 1));
    const auto* bytes = reinterpret_cast<const unsigned char*>(dna.data());
    for (std::size_t i = k - 1; i < dna.size(); ++i) {
        key = ((key << 2) | kBaseCode[bytes[i]]) & mask;
        counter.add(key, static_cast<std::uint32_t>(i + 1 - k));
    }
    return counter;
}

}  // namespace

// All k-mers of dna with their counts, most frequent first, then alphabetically. Use a hash map.
Frequencies frequencies(std::string_view dna, std::size_t k) {
    if (k == 0 || k > kMaxK || dna.size() < k) return {};

    const KmerCounter counter = countKmers(dna, k);
    std::vector<KmerCounter::Slot> entries;
    entries.reserve(counter.size());
    counter.forEach([&](const KmerCounter::Slot& s) { entries.push_back(s); });

    std::ranges::sort(entries, [](const auto& a, const auto& b) {
        return a.count != b.count ? a.count > b.count : a.key < b.key;
    });

    Frequencies result;
    result.reserve(entries.size());
    for (const auto& s : entries) result.emplace_back(dna.substr(s.first, k), s.count);
    return result;
}

// How many times probe occurs in dna (overlaps count): count all k-mers of its length in a hash map.
std::uint32_t occurrences(std::string_view dna, std::string_view probe) {
    const std::size_t k = probe.size();
    if (k == 0 || k > kMaxK || dna.size() < k) return 0;
    for (const char c : probe)
        if (c != 'A' && c != 'C' && c != 'G' && c != 'T') return 0;
    return countKmers(dna, k).count(packKmer(probe));
}
// END ALGORITHM

int main(int argc, char** argv) {
    std::ifstream file(argv[1], std::ios::binary);
    const std::string dna{std::istreambuf_iterator<char>(file), {}};

    auto start = std::chrono::steady_clock::now();
    const std::array<Frequencies, 2> blocks = {frequencies(dna, 1), frequencies(dna, 2)};
    std::array<std::uint32_t, kProbes.size()> found{};
    for (std::size_t i = 0; i < kProbes.size(); ++i) found[i] = occurrences(dna, kProbes[i]);
    auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now() - start).count();

    for (std::size_t k = 1; k <= 2; ++k) {
        for (const auto& [kmer, n] : blocks[k - 1])
            std::printf("%.*s %.3f\n", static_cast<int>(kmer.size()), kmer.data(), 100.0 * n / (dna.size() + 1 - k));
        std::printf("\n");
    }
    for (std::size_t i = 0; i < kProbes.size(); ++i)
        std::printf("%u\t%.*s\n", found[i], static_cast<int>(kProbes[i].size()), kProbes[i].data());
    std::fprintf(stderr, "time_ns=%lld\n", static_cast<long long>(ns));
}
