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
constexpr std::string_view kAlphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
constexpr std::uint8_t kInvalid = 0xFF;

constexpr std::array<std::uint8_t, 256> make_table() {
    std::array<std::uint8_t, 256> table{};
    table.fill(kInvalid);
    for (std::size_t i = 0; i < kAlphabet.size(); ++i) table[static_cast<unsigned char>(kAlphabet[i])] = i;
    return table;
}
constexpr auto kTable = make_table();

// Returns the decoded bytes, or nothing if the text is not valid Base64.
std::optional<std::vector<std::uint8_t>> decode(std::string_view text) {
    if (text.size() % 4 != 0) return std::nullopt;
    std::vector<std::uint8_t> out(text.size() / 4 * 3);
    std::uint8_t* dst = out.data();
    for (std::size_t i = 0; i < text.size(); i += 4) {
        const std::uint32_t a = kTable[static_cast<unsigned char>(text[i])];
        const std::uint32_t b = kTable[static_cast<unsigned char>(text[i + 1])];
        const std::uint32_t c = kTable[static_cast<unsigned char>(text[i + 2])];
        const std::uint32_t d = kTable[static_cast<unsigned char>(text[i + 3])];
        if ((a | b | c | d) & 0xC0) return std::nullopt;  // valid sextets are below 64
        const std::uint32_t word = a << 18 | b << 12 | c << 6 | d;
        *dst++ = word >> 16;
        *dst++ = word >> 8;
        *dst++ = word;
    }
    return out;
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
