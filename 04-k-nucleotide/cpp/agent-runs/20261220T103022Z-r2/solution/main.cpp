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
using Frequencies = std::vector<std::pair<std::string_view, std::uint32_t>>;

constexpr std::array<std::string_view, 5> kProbes = {"GGT", "GGTA", "GGTATT", "GGTATTTTAATT", "GGTATTTTAATTTATAGT"};

namespace {

// A k-mer of up to 32 bases packed two bits per base. The code is not alphabetical, so output is sorted on text.
using PackedKmer = std::uint64_t;
constexpr std::size_t kMaxPackedK = 32;

constexpr PackedKmer encode(char base) noexcept {
    // A=0x41 -> 0, C=0x43 -> 1, T=0x54 -> 2, G=0x47 -> 3: a bijection on the four valid bases.
    return (static_cast<unsigned char>(base) >> 1) & 3u;
}

constexpr PackedKmer pack(std::string_view kmer) noexcept {
    PackedKmer key = 0;
    for (char base : kmer) key = (key << 2) | encode(base);
    return key;
}

// Open-addressing hash map from packed k-mer to its count and the position of its first occurrence.
// Linear probing over a power-of-two table; a zero count marks an empty slot, so every key value is usable.
class KmerTable {
public:
    struct Slot {
        PackedKmer key = 0;
        std::uint32_t count = 0;
        std::uint32_t first = 0;
    };

    explicit KmerTable(std::size_t expected_keys) {
        unsigned bits = 4;
        while ((std::size_t{1} << bits) < expected_keys * 2) ++bits;
        rehash(bits);
    }

    void add(PackedKmer key, std::uint32_t position) {
        Slot& slot = find(key);
        if (slot.count != 0) {
            ++slot.count;
            return;
        }
        slot = {key, 1, position};
        if (++size_ * 2 > slots_.size()) rehash(bits_ + 1);
    }

    [[nodiscard]] std::uint32_t count(PackedKmer key) const noexcept {
        for (std::size_t i = index(key);; i = (i + 1) & mask_) {
            const Slot& slot = slots_[i];
            if (slot.count == 0) return 0;
            if (slot.key == key) return slot.count;
        }
    }

    [[nodiscard]] std::size_t size() const noexcept { return size_; }
    [[nodiscard]] const std::vector<Slot>& slots() const noexcept { return slots_; }

private:
    [[nodiscard]] std::size_t index(PackedKmer key) const noexcept {
        // Fibonacci hashing: the high bits of the product depend on every key bit.
        return static_cast<std::size_t>((key * 0x9E3779B97F4A7C15ull) >> (64 - bits_));
    }

    Slot& find(PackedKmer key) noexcept {
        for (std::size_t i = index(key);; i = (i + 1) & mask_) {
            Slot& slot = slots_[i];
            if (slot.count == 0 || slot.key == key) return slot;
        }
    }

    void rehash(unsigned bits) {
        std::vector<Slot> old(std::size_t{1} << bits);
        old.swap(slots_);
        bits_ = bits;
        mask_ = slots_.size() - 1;
        for (const Slot& slot : old)
            if (slot.count != 0) find(slot.key) = slot;
    }

    std::vector<Slot> slots_;
    std::size_t mask_ = 0;
    unsigned bits_ = 0;
    std::size_t size_ = 0;
};

// Counts every k-mer of dna (1 <= k <= 32, k <= dna.size()) with a rolling two-bit encoding.
KmerTable count_packed(std::string_view dna, std::size_t k) {
    const std::size_t windows = dna.size() - k + 1;
    // There are at most 4^k distinct k-mers; for long k start small and let the table grow.
    const std::size_t distinct_bound = k < 8 ? std::size_t{1} << (2 * k) : std::size_t{1} << 16;
    KmerTable table(std::min(windows, distinct_bound));

    const PackedKmer mask = k == kMaxPackedK ? ~PackedKmer{0} : (PackedKmer{1} << (2 * k)) - 1;
    PackedKmer key = pack(dna.substr(0, k - 1));
    for (std::size_t i = 0; i < windows; ++i) {
        key = ((key << 2) | encode(dna[i + k - 1])) & mask;
        table.add(key, static_cast<std::uint32_t>(i));
    }
    return table;
}

// Fallback for k-mers too long to pack: hash the text itself.
std::unordered_map<std::string_view, std::uint32_t> count_text(std::string_view dna, std::size_t k) {
    std::unordered_map<std::string_view, std::uint32_t> counts;
    for (std::size_t i = 0; i + k <= dna.size(); ++i) ++counts[dna.substr(i, k)];
    return counts;
}

}  // namespace

// All k-mers of dna with their counts, most frequent first, then alphabetically. Use a hash map.
Frequencies frequencies(std::string_view dna, std::size_t k) {
    Frequencies result;
    if (k == 0 || dna.size() < k) return result;

    if (k <= kMaxPackedK) {
        const KmerTable table = count_packed(dna, k);
        result.reserve(table.size());
        for (const auto& slot : table.slots())
            if (slot.count != 0) result.emplace_back(dna.substr(slot.first, k), slot.count);
    } else {
        const auto counts = count_text(dna, k);
        result.assign(counts.begin(), counts.end());
    }
    std::ranges::sort(result, [](const auto& a, const auto& b) {
        return a.second != b.second ? a.second > b.second : a.first < b.first;
    });
    return result;
}

// How many times probe occurs in dna (overlaps count): count all k-mers of its length in a hash map.
std::uint32_t occurrences(std::string_view dna, std::string_view probe) {
    const std::size_t k = probe.size();
    if (k == 0 || dna.size() < k) return 0;

    if (k <= kMaxPackedK) return count_packed(dna, k).count(pack(probe));
    const auto counts = count_text(dna, k);
    const auto it = counts.find(probe);
    return it == counts.end() ? 0 : it->second;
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
