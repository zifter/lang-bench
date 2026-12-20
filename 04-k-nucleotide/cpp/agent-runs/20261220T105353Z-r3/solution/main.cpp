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

// 2-bit codes in alphabetical order, so comparing packed k-mers compares the k-mers themselves.
constexpr std::array<std::uint8_t, 256> kBaseCode = [] {
    std::array<std::uint8_t, 256> table{};
    table['A'] = 0;
    table['C'] = 1;
    table['G'] = 2;
    table['T'] = 3;
    return table;
}();

// Longest supported k: a packed k-mer then fits in 62 bits, leaving all-ones free as the empty-slot marker.
constexpr std::size_t kMaxK = 31;

constexpr std::uint64_t kmerMask(std::size_t k) { return (std::uint64_t{1} << (2 * k)) - 1; }

std::uint64_t pack(std::string_view kmer) {
    std::uint64_t code = 0;
    for (const char c : kmer) code = (code << 2) | kBaseCode[static_cast<unsigned char>(c)];
    return code;
}

// Open-addressing hash map from packed k-mer to Value: linear probing, power-of-two capacity, load <= 1/2.
template <typename Value>
class KmerMap {
public:
    explicit KmerMap(std::size_t expected) { allocate(std::bit_ceil(std::max<std::size_t>(expected * 2, 16))); }

    // The value for key, value-initialised on first access.
    Value& operator[](std::uint64_t key) {
        std::size_t i = indexOf(key);
        for (;; i = (i + 1) & mask_) {
            Slot& slot = slots_[i];
            if (slot.key == key) return slot.value;
            if (slot.key == kEmpty) break;
        }
        if (2 * (size_ + 1) > slots_.size()) {
            grow();
            i = freeSlotFor(key);
        }
        ++size_;
        slots_[i] = {key, Value{}};
        return slots_[i].value;
    }

    // The value for key, or nullptr when absent.
    const Value* find(std::uint64_t key) const {
        for (std::size_t i = indexOf(key);; i = (i + 1) & mask_) {
            const Slot& slot = slots_[i];
            if (slot.key == key) return &slot.value;
            if (slot.key == kEmpty) return nullptr;
        }
    }

    std::size_t size() const { return size_; }

    template <typename Fn>
    void forEach(Fn&& fn) const {
        for (const Slot& slot : slots_)
            if (slot.key != kEmpty) fn(slot.key, slot.value);
    }

private:
    struct Slot {
        std::uint64_t key;
        Value value;
    };

    static constexpr std::uint64_t kEmpty = ~std::uint64_t{0};

    std::size_t indexOf(std::uint64_t key) const {
        return static_cast<std::size_t>((key * 0x9E3779B97F4A7C15ull) >> shift_);  // Fibonacci hashing
    }

    std::size_t freeSlotFor(std::uint64_t key) const {
        std::size_t i = indexOf(key);
        while (slots_[i].key != kEmpty) i = (i + 1) & mask_;
        return i;
    }

    void allocate(std::size_t capacity) {
        slots_.assign(capacity, Slot{kEmpty, Value{}});
        mask_ = capacity - 1;
        shift_ = 64 - std::countr_zero(capacity);
    }

    void grow() {
        std::vector<Slot> old = std::move(slots_);
        allocate(old.size() * 2);
        for (const Slot& slot : old)
            if (slot.key != kEmpty) slots_[freeSlotFor(slot.key)] = slot;
    }

    std::vector<Slot> slots_;
    std::size_t size_ = 0;
    std::size_t mask_ = 0;
    int shift_ = 64;
};

// Initial size hint: distinct k-mers are bounded by 4^k and by the number of windows. Capped so that
// inputs with few distinct long k-mers do not pay for a huge table up front; the map grows as needed.
std::size_t expectedDistinct(std::size_t windows, std::size_t k) {
    std::size_t bound = std::min(windows, std::size_t{1} << 16);
    if (k < 8) bound = std::min(bound, std::size_t{1} << (2 * k));
    return bound;
}

// Calls fn(code) for every k-mer window of dna, in order, with the k-mer packed into code.
template <typename Fn>
void forEachKmer(std::string_view dna, std::size_t k, Fn&& fn) {
    const std::uint64_t mask = kmerMask(k);
    std::uint64_t code = pack(dna.substr(0, k - 1));
    for (std::size_t end = k - 1; end < dna.size(); ++end) {
        code = ((code << 2) | kBaseCode[static_cast<unsigned char>(dna[end])]) & mask;
        fn(code);
    }
}

}  // namespace

// All k-mers of dna with their counts, most frequent first, then alphabetically. Use a hash map.
Frequencies frequencies(std::string_view dna, std::size_t k) {
    if (k == 0 || k > kMaxK || dna.size() < k) return {};

    struct Entry {
        std::uint32_t count;
        std::size_t start;  // where one occurrence begins, so the result can view into dna
    };
    KmerMap<Entry> counts(expectedDistinct(dna.size() - k + 1, k));
    std::size_t start = 0;
    forEachKmer(dna, k, [&](std::uint64_t code) {
        Entry& entry = counts[code];
        if (entry.count++ == 0) entry.start = start;
        ++start;
    });

    std::vector<std::pair<std::uint64_t, Entry>> sorted;
    sorted.reserve(counts.size());
    counts.forEach([&](std::uint64_t code, const Entry& entry) { sorted.emplace_back(code, entry); });
    // Codes order like the k-mers they encode, so they serve as the alphabetical tie-break.
    std::ranges::sort(sorted, [](const auto& a, const auto& b) {
        return a.second.count != b.second.count ? a.second.count > b.second.count : a.first < b.first;
    });

    Frequencies result;
    result.reserve(sorted.size());
    for (const auto& [code, entry] : sorted) result.emplace_back(dna.substr(entry.start, k), entry.count);
    return result;
}

// How many times probe occurs in dna (overlaps count): count all k-mers of its length in a hash map.
std::uint32_t occurrences(std::string_view dna, std::string_view probe) {
    const std::size_t k = probe.size();
    if (k == 0 || k > kMaxK || dna.size() < k) return 0;

    KmerMap<std::uint32_t> counts(expectedDistinct(dna.size() - k + 1, k));
    forEachKmer(dna, k, [&](std::uint64_t code) { ++counts[code]; });
    const std::uint32_t* count = counts.find(pack(probe));
    return count ? *count : 0;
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
