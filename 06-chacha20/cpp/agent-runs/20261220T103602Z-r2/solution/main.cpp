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
namespace chacha {

constexpr std::size_t block_bytes = 64;
// Blocks computed side by side. The lane loops below have a fixed trip count, so the compiler turns each
// lane-wise operation into one vector instruction (8 x 32-bit lanes = one AVX2 register).
constexpr std::size_t lanes = 8;
constexpr std::size_t chunk_bytes = lanes * block_bytes;

using Lanes = std::array<u32, lanes>;
using State = std::array<u32, 16>;
using Chunk = std::array<u8, chunk_bytes>;

constexpr u32 to_le(u32 v) noexcept {
    if constexpr (std::endian::native == std::endian::big) {
        return (v << 24) | ((v & 0xff00u) << 8) | ((v >> 8) & 0xff00u) | (v >> 24);
    } else {
        return v;
    }
}

// One quarter round applied to the same four state words of every lane.
[[gnu::always_inline]] inline void quarter_round(Lanes& a, Lanes& b, Lanes& c, Lanes& d) noexcept {
    for (std::size_t l = 0; l < lanes; ++l) { a[l] += b[l]; d[l] = std::rotl(d[l] ^ a[l], 16); }
    for (std::size_t l = 0; l < lanes; ++l) { c[l] += d[l]; b[l] = std::rotl(b[l] ^ c[l], 12); }
    for (std::size_t l = 0; l < lanes; ++l) { a[l] += b[l]; d[l] = std::rotl(d[l] ^ a[l], 8); }
    for (std::size_t l = 0; l < lanes; ++l) { c[l] += d[l]; b[l] = std::rotl(b[l] ^ c[l], 7); }
}

// The initial state (constants, key, block counter word left at zero, nonce).
State initial_state(std::span<const u8, 32> key, std::span<const u8, 12> nonce) noexcept {
    State s{0x61707865, 0x3320646e, 0x79622d32, 0x6b206574};
    for (std::size_t i = 0; i < 8; ++i) s[4 + i] = load_le(&key[4 * i]);
    for (std::size_t i = 0; i < 3; ++i) s[13 + i] = load_le(&nonce[4 * i]);
    return s;
}

// Keystream for `lanes` consecutive blocks starting at `counter` (wrapping mod 2^32), serialized in order.
[[gnu::always_inline]] inline Chunk keystream(const State& s, u32 counter) noexcept {
    std::array<Lanes, 16> x;
    for (std::size_t i = 0; i < 16; ++i) x[i].fill(s[i]);
    for (std::size_t l = 0; l < lanes; ++l) x[12][l] = counter + static_cast<u32>(l);
    const Lanes counters = x[12];

    for (int round = 0; round < 10; ++round) {
        quarter_round(x[0], x[4], x[8], x[12]);
        quarter_round(x[1], x[5], x[9], x[13]);
        quarter_round(x[2], x[6], x[10], x[14]);
        quarter_round(x[3], x[7], x[11], x[15]);
        quarter_round(x[0], x[5], x[10], x[15]);
        quarter_round(x[1], x[6], x[11], x[12]);
        quarter_round(x[2], x[7], x[8], x[13]);
        quarter_round(x[3], x[4], x[9], x[14]);
    }

    for (std::size_t i = 0; i < 16; ++i) {
        for (std::size_t l = 0; l < lanes; ++l) x[i][l] += i == 12 ? counters[l] : s[i];
    }
    // Transpose to block order: word i of block l becomes bytes [64 l + 4 i, 64 l + 4 i + 4).
    std::array<u32, lanes * 16> words;
    for (std::size_t l = 0; l < lanes; ++l) {
        for (std::size_t i = 0; i < 16; ++i) words[16 * l + i] = to_le(x[i][l]);
    }
    return std::bit_cast<Chunk>(words);
}

}  // namespace chacha

// Encrypt (or decrypt) data in place with ChaCha20 (RFC 8439, section 2.4): the keystream blocks for
// counter, counter + 1, ... XORed into the data.
void xor_stream(std::span<const std::uint8_t, 32> key, std::uint32_t counter, std::span<const std::uint8_t, 12> nonce,
                std::span<std::uint8_t> data) {
    using namespace chacha;
    const State s = initial_state(key, nonce);

    while (data.size() >= chunk_bytes) {
        const Chunk ks = keystream(s, counter);
        for (std::size_t i = 0; i < chunk_bytes; ++i) data[i] ^= ks[i];
        data = data.subspan(chunk_bytes);
        counter += lanes;
    }
    if (!data.empty()) {
        const Chunk ks = keystream(s, counter);
        for (std::size_t i = 0; i < data.size(); ++i) data[i] ^= ks[i];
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
