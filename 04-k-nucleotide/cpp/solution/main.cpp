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
using Counts = std::unordered_map<std::string_view, std::uint32_t>;
using Frequencies = std::vector<std::pair<std::string_view, std::uint32_t>>;

constexpr std::array<std::string_view, 5> kProbes = {"GGT", "GGTA", "GGTATT", "GGTATTTTAATT", "GGTATTTTAATTTATAGT"};

Counts count(std::string_view dna, std::size_t k) {
    Counts counts;
    for (std::size_t i = 0; i + k <= dna.size(); ++i) ++counts[dna.substr(i, k)];
    return counts;
}

// k-mers sorted by count, most frequent first, then alphabetically.
Frequencies frequencies(std::string_view dna, std::size_t k) {
    const Counts counts = count(dna, k);
    Frequencies sorted(counts.begin(), counts.end());
    std::sort(sorted.begin(), sorted.end(), [](const auto& a, const auto& b) {
        return a.second != b.second ? a.second > b.second : a.first < b.first;
    });
    return sorted;
}

std::uint32_t occurrences(std::string_view dna, std::string_view probe) {
    const Counts counts = count(dna, probe.size());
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
