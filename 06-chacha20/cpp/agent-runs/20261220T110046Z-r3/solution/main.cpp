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
// Blocks computed side by side. Each state word is held as a row across lanes, so every step of the round
// function is a loop over lanes that the compiler turns into one vector instruction.
constexpr std::size_t lanes = 8;
constexpr std::size_t chunk_bytes = lanes * block_bytes;

using State = std::array<u32, 16>;
using Row = std::array<u32, lanes>;
using WideState = std::array<Row, 16>;

// One half of a quarter round on all lanes: x[a] += x[b]; x[d] = rotl(x[d] ^ x[a], shift).
[[gnu::always_inline]] inline void add_xor_rotate(WideState& x, int a, int b, int d, int shift) {
    for (std::size_t l = 0; l < lanes; ++l) {
        x[a][l] += x[b][l];
        x[d][l] = std::rotl(x[d][l] ^ x[a][l], shift);
    }
}

[[gnu::always_inline]] inline void quarter_round(WideState& x, int a, int b, int c, int d) {
    add_xor_rotate(x, a, b, d, 16);
    add_xor_rotate(x, c, d, b, 12);
    add_xor_rotate(x, a, b, d, 8);
    add_xor_rotate(x, c, d, b, 7);
}

State initial_state(std::span<const u8, 32> key, u32 counter, std::span<const u8, 12> nonce) {
    State s{0x61707865, 0x3320646e, 0x79622d32, 0x6b206574};
    for (std::size_t i = 0; i < 8; ++i) s[4 + i] = load_le(&key[4 * i]);
    s[12] = counter;
    for (std::size_t i = 0; i < 3; ++i) s[13 + i] = load_le(&nonce[4 * i]);
    return s;
}

inline void store_le(u8* p, u32 v) {
    p[0] = static_cast<u8>(v);
    p[1] = static_cast<u8>(v >> 8);
    p[2] = static_cast<u8>(v >> 16);
    p[3] = static_cast<u8>(v >> 24);
}

// Serialized keystream of the `lanes` consecutive blocks whose first counter is input[12].
void keystream(const State& input, std::span<u8, chunk_bytes> out) {
    WideState x;
    for (std::size_t w = 0; w < 16; ++w) x[w].fill(input[w]);
    for (std::size_t l = 0; l < lanes; ++l) x[12][l] = input[12] + static_cast<u32>(l);  // wraps mod 2^32
    const WideState init = x;
    for (int i = 0; i < 10; ++i) {
        quarter_round(x, 0, 4, 8, 12);
        quarter_round(x, 1, 5, 9, 13);
        quarter_round(x, 2, 6, 10, 14);
        quarter_round(x, 3, 7, 11, 15);
        quarter_round(x, 0, 5, 10, 15);
        quarter_round(x, 1, 6, 11, 12);
        quarter_round(x, 2, 7, 8, 13);
        quarter_round(x, 3, 4, 9, 14);
    }
    for (std::size_t w = 0; w < 16; ++w)
        for (std::size_t l = 0; l < lanes; ++l) store_le(&out[l * block_bytes + 4 * w], x[w][l] + init[w][l]);
}

}  // namespace chacha

// Encrypt (or decrypt) data in place with ChaCha20 (RFC 8439, section 2.4): the keystream blocks for
// counter, counter + 1, ... XORed into the data. The block counter wraps modulo 2^32.
void xor_stream(std::span<const std::uint8_t, 32> key, std::uint32_t counter, std::span<const std::uint8_t, 12> nonce,
                std::span<std::uint8_t> data) {
    using namespace chacha;
    State state = initial_state(key, counter, nonce);
    alignas(64) std::array<u8, chunk_bytes> ks;
    while (!data.empty()) {
        keystream(state, ks);
        const std::size_t n = std::min(data.size(), chunk_bytes);
        for (std::size_t i = 0; i < n; ++i) data[i] ^= ks[i];
        data = data.subspan(n);
        state[12] += lanes;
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
