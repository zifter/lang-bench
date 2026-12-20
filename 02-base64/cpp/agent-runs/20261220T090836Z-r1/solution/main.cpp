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
namespace {

// Any byte outside the alphabet maps to an entry with this bit set. It lies above the 24 payload bits,
// so it survives OR-ing the four per-position entries together and can be checked once at the end.
constexpr std::uint32_t kInvalid = 0x8000'0000u;

constexpr int sextet(unsigned char c) noexcept {
    if (c >= 'A' && c <= 'Z') return c - 'A';
    if (c >= 'a' && c <= 'z') return c - 'a' + 26;
    if (c >= '0' && c <= '9') return c - '0' + 52;
    if (c == '+') return 62;
    if (c == '/') return 63;
    return -1;
}

// tables[i][c]: the 6-bit value of character c already shifted into its place within the 24-bit group
// for position i of a quad, or kInvalid.
using DecodeTables = std::array<std::array<std::uint32_t, 256>, 4>;

constexpr DecodeTables make_tables() noexcept {
    DecodeTables tables{};
    for (int pos = 0; pos < 4; ++pos) {
        const int shift = 18 - 6 * pos;
        for (int c = 0; c < 256; ++c) {
            const int v = sextet(static_cast<unsigned char>(c));
            tables[pos][c] = v < 0 ? kInvalid : static_cast<std::uint32_t>(v) << shift;
        }
    }
    return tables;
}

constexpr DecodeTables kTables = make_tables();

inline std::uint32_t decode_quad(const unsigned char* in) noexcept {
    return kTables[0][in[0]] | kTables[1][in[1]] | kTables[2][in[2]] | kTables[3][in[3]];
}

inline void store_triple(std::uint8_t* out, std::uint32_t group) noexcept {
    out[0] = static_cast<std::uint8_t>(group >> 16);
    out[1] = static_cast<std::uint8_t>(group >> 8);
    out[2] = static_cast<std::uint8_t>(group);
}

}  // namespace

std::optional<std::vector<std::uint8_t>> decode(std::string_view text) {
    if (text.size() % 4 != 0) return std::nullopt;

    const std::size_t quads = text.size() / 4;
    std::vector<std::uint8_t> out(quads * 3);

    const auto* in = reinterpret_cast<const unsigned char*>(text.data());
    std::uint8_t* dst = out.data();
    std::uint32_t error = 0;

    // Main loop: two quads per iteration to give the CPU independent lookups to overlap.
    std::size_t q = 0;
    for (; q + 2 <= quads; q += 2, in += 8, dst += 6) {
        const std::uint32_t a = decode_quad(in);
        const std::uint32_t b = decode_quad(in + 4);
        error |= a | b;
        store_triple(dst, a);
        store_triple(dst + 3, b);
    }
    if (q < quads) {
        const std::uint32_t a = decode_quad(in);
        error |= a;
        store_triple(dst, a);
    }

    if (error & kInvalid) return std::nullopt;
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
