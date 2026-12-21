// Inflate: decompress a raw DEFLATE stream (RFC 1951).
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <optional>
#include <span>
#include <string>
#include <vector>

// BEGIN ALGORITHM
namespace {

struct Malformed {};  // thrown on any malformed stream; inflate() turns it into nullopt

// Reads bits least-significant first, as DEFLATE packs them.
class BitReader {
public:
    explicit BitReader(std::span<const std::uint8_t> in) : in_(in) {}

    // At least n (<= 32) bits in the buffer, or as many as the input has left.
    void refill() {
        while (count_ <= 56 && pos_ < in_.size()) {
            bits_ |= std::uint64_t{in_[pos_++]} << count_;
            count_ += 8;
        }
    }
    std::uint32_t peek(int n) {
        if (count_ < n) refill();
        return static_cast<std::uint32_t>(bits_ & ((std::uint64_t{1} << n) - 1));
    }
    void consume(int n) {
        if (n > count_) throw Malformed{};  // the stream ended inside a code
        bits_ >>= n;
        count_ -= n;
    }
    std::uint32_t take(int n) {
        const std::uint32_t v = peek(n);
        consume(n);
        return v;
    }
    // Drops the bits up to the next byte boundary and returns the reader to whole bytes.
    void align_to_byte() {
        consume(count_ % 8);
        pos_ -= count_ / 8;
        bits_ = 0;
        count_ = 0;
    }
    std::span<const std::uint8_t> bytes(std::size_t n) {
        if (in_.size() - pos_ < n) throw Malformed{};
        auto s = in_.subspan(pos_, n);
        pos_ += n;
        return s;
    }

private:
    std::span<const std::uint8_t> in_;
    std::size_t pos_ = 0;
    std::uint64_t bits_ = 0;
    int count_ = 0;
};

// A canonical Huffman code as a lookup table indexed by the next `bits` input bits.
// Each entry is symbol << 4 | code length; 0 marks a bit pattern that is no code.
struct Huffman {
    int bits = 0;
    std::vector<std::uint16_t> table;

    explicit Huffman(std::span<const std::uint8_t> lengths) {
        std::array<int, 16> count{};
        for (auto len : lengths) ++count[len];
        count[0] = 0;
        int left = 1;  // over-subscription check (RFC 1951 3.2.2)
        for (int len = 1; len <= 15; ++len) {
            left = left * 2 - count[len];
            if (left < 0) throw Malformed{};
            if (count[len]) bits = len;
        }
        table.assign(std::size_t{1} << bits, 0);
        std::array<int, 16> next{};
        for (int len = 1, code = 0; len <= 15; ++len) {
            code = (code + count[len - 1]) << 1;
            next[len] = code;
        }
        for (std::size_t sym = 0; sym < lengths.size(); ++sym) {
            const int len = lengths[sym];
            if (len == 0) continue;
            int code = next[len]++, rev = 0;
            for (int i = 0; i < len; ++i, code >>= 1) rev = rev << 1 | (code & 1);
            for (std::size_t i = rev; i < table.size(); i += std::size_t{1} << len)
                table[i] = static_cast<std::uint16_t>(sym << 4 | len);
        }
    }

    int decode(BitReader& in) const {
        const std::uint16_t entry = table[in.peek(bits)];
        if (entry == 0) throw Malformed{};
        in.consume(entry & 15);
        return entry >> 4;
    }
};

constexpr std::array<std::uint16_t, 29> kLengthBase = {3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31,
                                                        35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258};
constexpr std::array<std::uint8_t, 29> kLengthExtra = {0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2,
                                                       2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0};
constexpr std::array<std::uint16_t, 30> kDistBase = {1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129,
                                                      193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097,
                                                      6145, 8193, 12289, 16385, 24577};
constexpr std::array<std::uint8_t, 30> kDistExtra = {0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6,
                                                     6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13};

void inflate_block(BitReader& in, std::vector<std::uint8_t>& out, const Huffman& lit, const Huffman& dist) {
    for (;;) {
        const int sym = lit.decode(in);
        if (sym < 256) {
            out.push_back(static_cast<std::uint8_t>(sym));
        } else if (sym == 256) {
            return;
        } else {
            if (sym > 285) throw Malformed{};
            const std::size_t len = kLengthBase[sym - 257] + in.take(kLengthExtra[sym - 257]);
            const int dsym = dist.decode(in);
            if (dsym > 29) throw Malformed{};
            const std::size_t d = kDistBase[dsym] + in.take(kDistExtra[dsym]);
            if (d > out.size()) throw Malformed{};
            const std::size_t from = out.size() - d;
            for (std::size_t i = 0; i < len; ++i) out.push_back(out[from + i]);  // may overlap what it writes
        }
    }
}

std::pair<Huffman, Huffman> dynamic_codes(BitReader& in) {
    const int nlit = in.take(5) + 257, ndist = in.take(5) + 1, nclen = in.take(4) + 4;
    constexpr std::array<int, 19> kOrder = {16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15};
    std::array<std::uint8_t, 19> clen{};
    for (int i = 0; i < nclen; ++i) clen[kOrder[i]] = static_cast<std::uint8_t>(in.take(3));
    const Huffman clcode(clen);
    std::vector<std::uint8_t> lengths;
    lengths.reserve(nlit + ndist);
    while (lengths.size() < static_cast<std::size_t>(nlit + ndist)) {
        const int sym = clcode.decode(in);
        if (sym < 16) {
            lengths.push_back(static_cast<std::uint8_t>(sym));
            continue;
        }
        std::uint8_t value = 0;
        int repeat;
        if (sym == 16) {
            if (lengths.empty()) throw Malformed{};
            value = lengths.back();
            repeat = 3 + in.take(2);
        } else {
            repeat = sym == 17 ? 3 + in.take(3) : 11 + in.take(7);
        }
        if (lengths.size() + repeat > static_cast<std::size_t>(nlit + ndist)) throw Malformed{};
        lengths.insert(lengths.end(), repeat, value);
    }
    const std::span<const std::uint8_t> all(lengths);
    return {Huffman(all.first(nlit)), Huffman(all.subspan(nlit))};
}

const std::pair<Huffman, Huffman>& fixed_codes() {
    static const auto codes = [] {
        std::array<std::uint8_t, 288> lit{};
        for (int i = 0; i < 288; ++i) lit[i] = i < 144 ? 8 : i < 256 ? 9 : i < 280 ? 7 : 8;
        std::array<std::uint8_t, 30> dist{};
        dist.fill(5);
        return std::pair{Huffman(lit), Huffman(dist)};
    }();
    return codes;
}

}  // namespace

// The decompressed bytes, or nothing if the stream is malformed.
std::optional<std::vector<std::uint8_t>> inflate(std::span<const std::uint8_t> stream) {
    BitReader in(stream);
    std::vector<std::uint8_t> out;
    try {
        bool final = false;
        while (!final) {
            final = in.take(1);
            switch (in.take(2)) {
                case 0: {
                    in.align_to_byte();
                    const auto header = in.bytes(4);
                    const unsigned len = header[0] | header[1] << 8, nlen = header[2] | header[3] << 8;
                    if (len != (~nlen & 0xFFFF)) throw Malformed{};
                    const auto data = in.bytes(len);
                    out.insert(out.end(), data.begin(), data.end());
                    break;
                }
                case 1: {
                    const auto& [lit, dist] = fixed_codes();
                    inflate_block(in, out, lit, dist);
                    break;
                }
                case 2: {
                    const auto [lit, dist] = dynamic_codes(in);
                    inflate_block(in, out, lit, dist);
                    break;
                }
                default:
                    throw Malformed{};
            }
        }
    } catch (const Malformed&) {
        return std::nullopt;
    }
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
