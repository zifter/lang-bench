// Inflate with zlib-ng 2.3.3 in zlib-compatible mode (a C library), raw DEFLATE.
#include <zlib.h>

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <cstdlib>
#include <iterator>
#include <memory>
#include <optional>
#include <vector>

// BEGIN ALGORITHM
// The output buffer comes from calloc: fresh zero pages from the system, not written until the decoder writes them,
// as Rattle's vec![0u8; n] does in Anthropic's driver. (A std::vector of that size would zero 64 MiB inside the timer.)
struct Buffer {
    std::unique_ptr<std::uint8_t, decltype(&std::free)> data{nullptr, &std::free};
    std::size_t size = 0;
};

// The decompressed bytes, or nothing if the stream is malformed. zlib-ng decodes into a caller's buffer;
// like Rattle's benchmark driver, this one offers 64 MiB.
std::optional<Buffer> inflate(const std::vector<std::uint8_t>& stream) {
    constexpr std::size_t capacity = 64 << 20;
    Buffer out;
    out.data.reset(static_cast<std::uint8_t*>(std::calloc(capacity, 1)));
    if (!out.data) return std::nullopt;
    z_stream z{};
    if (inflateInit2(&z, -15) != Z_OK) return std::nullopt;
    z.next_in = const_cast<Bytef*>(stream.data());
    z.avail_in = static_cast<uInt>(stream.size());
    z.next_out = out.data.get();
    z.avail_out = static_cast<uInt>(capacity);
    const int result = ::inflate(&z, Z_FINISH);
    const std::size_t written = z.total_out;
    inflateEnd(&z);
    if (result != Z_STREAM_END) return std::nullopt;  // malformed, or the stream ended before its final block
    out.size = written;
    return out;
}
// END ALGORITHM

int main(int argc, char** argv) {
    std::ifstream file(argv[1], std::ios::binary);
    const std::vector<std::uint8_t> stream{std::istreambuf_iterator<char>(file), {}};

    auto start = std::chrono::steady_clock::now();
    const auto out = inflate(stream);
    auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now() - start).count();

    if (out) std::fwrite(out->data.get(), 1, out->size, stdout);
    else std::fputs("invalid input\n", stdout);
    std::fprintf(stderr, "time_ns=%lld\n", static_cast<long long>(ns));
}
