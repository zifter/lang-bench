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
// Encrypt (or decrypt) data in place with ChaCha20 (RFC 8439, section 2.4): the keystream blocks for
// counter, counter + 1, ... XORed into the data.
void xor_stream(std::span<const std::uint8_t, 32> key, std::uint32_t counter, std::span<const std::uint8_t, 12> nonce,
                std::span<std::uint8_t> data) {
    // TODO: implement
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
