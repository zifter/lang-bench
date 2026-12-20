// Base64 decoding (RFC 4648, standard alphabet, no padding, no whitespace).
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

// BEGIN ALGORITHM
// Decode Base64 (standard alphabet, no padding, no whitespace).
// Returns the decoded bytes, or std::nullopt if the text is not valid in this format.
std::optional<std::vector<std::uint8_t>> decode(std::string_view text) {
    // TODO: implement
    return std::nullopt;
}
// END ALGORITHM

int main(int argc, char** argv) {
    std::ifstream file(argv[1], std::ios::binary);
    const std::string text{std::istreambuf_iterator<char>(file), {}};

    auto start = std::chrono::steady_clock::now();
    const auto out = decode(text);
    auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now() - start).count();

    if (out) std::fwrite(out->data(), 1, out->size(), stdout);
    else std::fputs("invalid input\n", stdout);
    std::fprintf(stderr, "time_ns=%lld\n", static_cast<long long>(ns));
}
