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

constexpr std::size_t block_size = 64;
constexpr std::size_t lanes = 8;  // blocks computed together; the per-lane loops map onto SIMD registers
constexpr std::size_t chunk_size = lanes * block_size;

constexpr std::array<u32, 4> sigma{0x61707865, 0x3320646e, 0x79622d32, 0x6b206574};  // "expand 32-byte k"

// One ChaCha state word across `lanes` independent blocks.
using Lane = std::array<u32, lanes>;
using State = std::array<u32, 16>;

inline void quarter_round(Lane& a, Lane& b, Lane& c, Lane& d) {
    for (std::size_t l = 0; l < lanes; ++l) {
        a[l] += b[l]; d[l] = std::rotl(d[l] ^ a[l], 16);
        c[l] += d[l]; b[l] = std::rotl(b[l] ^ c[l], 12);
        a[l] += b[l]; d[l] = std::rotl(d[l] ^ a[l], 8);
        c[l] += d[l]; b[l] = std::rotl(b[l] ^ c[l], 7);
    }
}

inline void store_le(u8* p, u32 v) {
    p[0] = static_cast<u8>(v);
    p[1] = static_cast<u8>(v >> 8);
    p[2] = static_cast<u8>(v >> 16);
    p[3] = static_cast<u8>(v >> 24);
}

// Initial state (RFC 8439, section 2.3); the counter word (12) is filled in per block.
State initial_state(std::span<const u8, 32> key, std::span<const u8, 12> nonce) {
    State s{};
    std::ranges::copy(sigma, s.begin());
    for (std::size_t i = 0; i < 8; ++i) s[4 + i] = load_le(&key[4 * i]);
    for (std::size_t i = 0; i < 3; ++i) s[13 + i] = load_le(&nonce[4 * i]);
    return s;
}

// Keystream of `lanes` consecutive blocks starting at `counter` (wrapping mod 2^32), serialized in order.
void keystream_chunk(const State& base, u32 counter, std::array<u8, chunk_size>& out) {
    std::array<Lane, 16> init;
    for (std::size_t i = 0; i < 16; ++i) init[i].fill(base[i]);
    for (std::size_t l = 0; l < lanes; ++l) init[12][l] = counter + static_cast<u32>(l);

    std::array<Lane, 16> x = init;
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
    for (std::size_t i = 0; i < 16; ++i)
        for (std::size_t l = 0; l < lanes; ++l) store_le(&out[l * block_size + 4 * i], x[i][l] + init[i][l]);
}

}  // namespace chacha

// Encrypt (or decrypt) data in place with ChaCha20 (RFC 8439, section 2.4): the keystream blocks for
// counter, counter + 1, ... XORed into the data.
void xor_stream(std::span<const std::uint8_t, 32> key, std::uint32_t counter, std::span<const std::uint8_t, 12> nonce,
                std::span<std::uint8_t> data) {
    using namespace chacha;
    const State base = initial_state(key, nonce);
    alignas(64) std::array<u8, chunk_size> stream;

    while (!data.empty()) {
        keystream_chunk(base, counter, stream);
        const std::size_t n = std::min(chunk_size, data.size());
        for (std::size_t i = 0; i < n; ++i) data[i] ^= stream[i];
        data = data.subspan(n);
        counter += static_cast<u32>(lanes);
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
