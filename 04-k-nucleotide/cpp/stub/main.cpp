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

// All k-mers of dna with their counts, most frequent first, then alphabetically. Use a hash map.
Frequencies frequencies(std::string_view dna, std::size_t k) {
    // TODO: implement
    return {};
}

// How many times probe occurs in dna (overlaps count): count all k-mers of its length in a hash map.
std::uint32_t occurrences(std::string_view dna, std::string_view probe) {
    // TODO: implement
    return 0;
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
