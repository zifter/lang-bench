// Inflate with libdeflate 1.26 (a C library; the fastest unverified decoder in Rattle's own benchmark).
#include <libdeflate.h>

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <optional>
#include <vector>

// BEGIN ALGORITHM
// The decompressed bytes, or nothing if the stream is malformed. libdeflate decodes into a caller's buffer of
// known size; like Rattle's benchmark driver, this one offers 64 MiB.
std::optional<std::vector<std::uint8_t>> inflate(const std::vector<std::uint8_t>& stream) {
    std::vector<std::uint8_t> out(64 << 20);
    libdeflate_decompressor* d = libdeflate_alloc_decompressor();
    std::size_t in_used = 0, written = 0;
    const auto result =
        libdeflate_deflate_decompress_ex(d, stream.data(), stream.size(), out.data(), out.size(), &in_used, &written);
    libdeflate_free_decompressor(d);
    if (result != LIBDEFLATE_SUCCESS) return std::nullopt;
    out.resize(written);
    return out;
}
// END ALGORITHM

int main(int argc, char** argv) {
    std::ifstream file(argv[1], std::ios::binary);
    const std::vector<std::uint8_t> stream{std::istreambuf_iterator<char>(file), {}};

    auto start = std::chrono::steady_clock::now();
    const auto out = inflate(stream);
    auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now() - start).count();

    if (out) std::fwrite(out->data(), 1, out->size(), stdout);
    else std::fputs("invalid input\n", stdout);
    std::fprintf(stderr, "time_ns=%lld\n", static_cast<long long>(ns));
}
