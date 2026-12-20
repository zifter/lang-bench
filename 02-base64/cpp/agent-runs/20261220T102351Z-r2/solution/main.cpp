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

// Marker bit set for bytes outside the alphabet; it lies above the 24 data bits of a quad.
constexpr std::uint32_t kInvalid = 0x0100'0000u;

constexpr int sextet(unsigned char c) {
    if (c >= 'A' && c <= 'Z') return c - 'A';
    if (c >= 'a' && c <= 'z') return c - 'a' + 26;
    if (c >= '0' && c <= '9') return c - '0' + 52;
    if (c == '+') return 62;
    if (c == '/') return 63;
    return -1;
}

// Table for the character at position `pos` (0..3) of a quad: the sextet already shifted
// into its place in the 24-bit group, or kInvalid.
constexpr std::array<std::uint32_t, 256> make_table(int pos) {
    std::array<std::uint32_t, 256> t{};
    const int shift = 18 - 6 * pos;
    for (int c = 0; c < 256; ++c) {
        const int v = sextet(static_cast<unsigned char>(c));
        t[c] = v < 0 ? kInvalid : static_cast<std::uint32_t>(v) << shift;
    }
    return t;
}

constexpr std::array<std::array<std::uint32_t, 256>, 4> kTables{
    make_table(0), make_table(1), make_table(2), make_table(3)};

}  // namespace

std::optional<std::vector<std::uint8_t>> decode(std::string_view text) {
    if (text.size() % 4 != 0) return std::nullopt;

    const std::size_t quads = text.size() / 4;
    std::vector<std::uint8_t> out(quads * 3);

    const auto* in = reinterpret_cast<const unsigned char*>(text.data());
    std::uint8_t* dst = out.data();
    const auto& [t0, t1, t2, t3] = kTables;

    // Validation is folded into an accumulated flag so the hot loop has no data-dependent branches.
    std::uint32_t error = 0;
    for (std::size_t i = 0; i < quads; ++i, in += 4, dst += 3) {
        const std::uint32_t group = t0[in[0]] | t1[in[1]] | t2[in[2]] | t3[in[3]];
        error |= group;
        dst[0] = static_cast<std::uint8_t>(group >> 16);
        dst[1] = static_cast<std::uint8_t>(group >> 8);
        dst[2] = static_cast<std::uint8_t>(group);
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
