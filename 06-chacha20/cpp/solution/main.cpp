// ChaCha20 (RFC 8439): encrypt a message. A benchmark, not production crypto: use a vetted library for that.
#include <algorithm>
#include <array>
#include <bit>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <span>
#include <vector>

using u32 = std::uint32_t;
using u8 = std::uint8_t;

// Little-endian 32-bit word from 4 bytes.
u32 load_le(const u8* p) { return p[0] | p[1] << 8 | p[2] << 16 | static_cast<u32>(p[3]) << 24; }

// BEGIN ALGORITHM
constexpr void quarter_round(std::array<u32, 16>& s, int a, int b, int c, int d) {
    s[a] += s[b]; s[d] = std::rotl(s[d] ^ s[a], 16);
    s[c] += s[d]; s[b] = std::rotl(s[b] ^ s[c], 12);
    s[a] += s[b]; s[d] = std::rotl(s[d] ^ s[a], 8);
    s[c] += s[d]; s[b] = std::rotl(s[b] ^ s[c], 7);
}

// The 64-byte keystream block for one counter value (RFC 8439, section 2.3).
std::array<u8, 64> block(std::span<const u8, 32> key, u32 counter, std::span<const u8, 12> nonce) {
    std::array<u32, 16> init{0x61707865, 0x3320646e, 0x79622d32, 0x6b206574};
    for (int i = 0; i < 8; ++i) init[4 + i] = load_le(&key[4 * i]);
    init[12] = counter;
    for (int i = 0; i < 3; ++i) init[13 + i] = load_le(&nonce[4 * i]);

    std::array<u32, 16> s = init;
    for (int round = 0; round < 10; ++round) {
        quarter_round(s, 0, 4, 8, 12); quarter_round(s, 1, 5, 9, 13);
        quarter_round(s, 2, 6, 10, 14); quarter_round(s, 3, 7, 11, 15);
        quarter_round(s, 0, 5, 10, 15); quarter_round(s, 1, 6, 11, 12);
        quarter_round(s, 2, 7, 8, 13); quarter_round(s, 3, 4, 9, 14);
    }
    std::array<u8, 64> out;
    for (int i = 0; i < 16; ++i) {
        const u32 word = s[i] + init[i];
        for (int k = 0; k < 4; ++k) out[4 * i + k] = static_cast<u8>(word >> (8 * k));
    }
    return out;
}

// Encrypts (or decrypts) data in place (RFC 8439, section 2.4).
void xor_stream(std::span<const u8, 32> key, u32 counter, std::span<const u8, 12> nonce, std::span<u8> data) {
    for (std::size_t offset = 0; offset < data.size(); offset += 64, ++counter) {
        const auto ks = block(key, counter, nonce);
        const std::size_t n = std::min<std::size_t>(64, data.size() - offset);
        for (std::size_t i = 0; i < n; ++i) data[offset + i] ^= ks[i];
    }
}
// END ALGORITHM

int main(int argc, char** argv) {
    std::ifstream file(argv[1], std::ios::binary);
    std::vector<u8> input{std::istreambuf_iterator<char>(file), {}};
    const std::span<const u8> header(input.data(), 48);
    std::span<u8> data(input.data() + 48, input.size() - 48);

    auto start = std::chrono::steady_clock::now();
    xor_stream(header.subspan<0, 32>(), load_le(&header[44]), header.subspan<32, 12>(), data);
    auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now() - start).count();

    std::fwrite(data.data(), 1, data.size(), stdout);
    std::fprintf(stderr, "time_ns=%lld\n", static_cast<long long>(ns));
}
