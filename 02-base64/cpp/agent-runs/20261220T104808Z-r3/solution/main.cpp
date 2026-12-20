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
namespace {

// Any value with a bit at or above bit 24 marks an invalid character; valid quads
// combine into at most 24 bits.
constexpr std::uint32_t kInvalid = 0xFF000000u;

// Four lookup tables, one per position in a quad, with each 6-bit value pre-shifted
// to its place in the 24-bit group so a quad decodes with three ORs.
using DecodeTable = std::array<std::uint32_t, 256>;

consteval DecodeTable make_table(unsigned shift) {
    constexpr std::string_view alphabet =
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    DecodeTable table{};
    table.fill(kInvalid);
    for (std::uint32_t i = 0; i < alphabet.size(); ++i)
        table[static_cast<unsigned char>(alphabet[i])] = i << shift;
    return table;
}

constexpr DecodeTable kD0 = make_table(18);
constexpr DecodeTable kD1 = make_table(12);
constexpr DecodeTable kD2 = make_table(6);
constexpr DecodeTable kD3 = make_table(0);

inline std::uint32_t decode_quad(const unsigned char* in) noexcept {
    return kD0[in[0]] | kD1[in[1]] | kD2[in[2]] | kD3[in[3]];
}

inline void store_triple(std::uint8_t* out, std::uint32_t v) noexcept {
    out[0] = static_cast<std::uint8_t>(v >> 16);
    out[1] = static_cast<std::uint8_t>(v >> 8);
    out[2] = static_cast<std::uint8_t>(v);
}

} // namespace

// Decode Base64 (standard alphabet, no padding, no whitespace).
// Returns the decoded bytes, or std::nullopt if the text is not valid in this format.
std::optional<std::vector<std::uint8_t>> decode(std::string_view text) {
    if (text.size() % 4 != 0) return std::nullopt;

    const std::size_t quads = text.size() / 4;
    std::vector<std::uint8_t> out(quads * 3);

    const auto* in = reinterpret_cast<const unsigned char*>(text.data());
    std::uint8_t* dst = out.data();

    // Validity is accumulated branch-free and checked once per block, so the hot loop
    // stays free of data-dependent branches while bad input still exits early.
    constexpr std::size_t kBlockQuads = 1024;
    std::size_t q = 0;
    while (q < quads) {
        const std::size_t block_end = quads - q > kBlockQuads ? q + kBlockQuads : quads;
        std::uint32_t error = 0;
        for (; q + 4 <= block_end; q += 4, in += 16, dst += 12) {
            const std::uint32_t a = decode_quad(in);
            const std::uint32_t b = decode_quad(in + 4);
            const std::uint32_t c = decode_quad(in + 8);
            const std::uint32_t d = decode_quad(in + 12);
            error |= a | b | c | d;
            store_triple(dst, a);
            store_triple(dst + 3, b);
            store_triple(dst + 6, c);
            store_triple(dst + 9, d);
        }
        for (; q < block_end; ++q, in += 4, dst += 3) {
            const std::uint32_t v = decode_quad(in);
            error |= v;
            store_triple(dst, v);
        }
        if (error & kInvalid) return std::nullopt;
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
