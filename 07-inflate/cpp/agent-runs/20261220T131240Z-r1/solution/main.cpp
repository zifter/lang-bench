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
#include <algorithm>
#include <cstring>

namespace {

// Decode-table entry layout:
//   bits  0..3   codeword length in bits (for a subtable link: the subtable's index width)
//   bits  4..7   number of extra bits that follow the codeword
//   bits  8..11  flags
//   bits 16..31  value: literal byte, length/distance base, precode symbol or subtable offset
constexpr std::uint32_t kLiteral = 0x100;
constexpr std::uint32_t kEndOfBlock = 0x200;
constexpr std::uint32_t kSubtable = 0x400;
constexpr std::uint32_t kInvalid = 0x800;

constexpr std::uint32_t make_entry(std::uint32_t value, std::uint32_t extra, std::uint32_t flags) {
    return (value << 16) | (extra << 4) | flags;
}
constexpr unsigned entry_bits(std::uint32_t e) { return e & 0xF; }
constexpr unsigned entry_extra(std::uint32_t e) { return (e >> 4) & 0xF; }
constexpr std::uint32_t entry_value(std::uint32_t e) { return e >> 16; }

constexpr unsigned kMaxCodeLen = 15;
constexpr unsigned kLitLenSymbols = 288;
constexpr unsigned kDistSymbols = 32;
constexpr unsigned kPrecodeSymbols = 19;

constexpr unsigned kLitLenRootBits = 10;
constexpr unsigned kDistRootBits = 8;
constexpr unsigned kPrecodeRootBits = 7;

// Root table plus room for one maximal subtable per symbol: a safe bound even for incomplete codes.
constexpr std::size_t kLitLenTableSize =
    (1u << kLitLenRootBits) + kLitLenSymbols * (1u << (kMaxCodeLen - kLitLenRootBits));
constexpr std::size_t kDistTableSize = (1u << kDistRootBits) + kDistSymbols * (1u << (kMaxCodeLen - kDistRootBits));
constexpr std::size_t kPrecodeTableSize = 1u << kPrecodeRootBits;

constexpr std::array<std::uint32_t, kLitLenSymbols> kLitLenEntries = [] {
    constexpr std::array<std::uint16_t, 29> base{3,  4,  5,  6,  7,  8,  9,  10, 11,  13,  15,  17,  19,  23, 27,
                                                 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258};
    constexpr std::array<std::uint8_t, 29> extra{0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2,
                                                 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0};
    std::array<std::uint32_t, kLitLenSymbols> t{};
    for (unsigned s = 0; s < 256; ++s) t[s] = make_entry(s, 0, kLiteral);
    t[256] = make_entry(0, 0, kEndOfBlock);
    for (unsigned s = 257; s < 286; ++s) t[s] = make_entry(base[s - 257], extra[s - 257], 0);
    t[286] = t[287] = make_entry(0, 0, kInvalid);
    return t;
}();

constexpr std::array<std::uint32_t, kDistSymbols> kDistEntries = [] {
    constexpr std::array<std::uint16_t, 30> base{1,    2,    3,    4,    5,    7,     9,     13,    17,    25,
                                                 33,   49,   65,   97,   129,  193,   257,   385,   513,   769,
                                                 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577};
    std::array<std::uint32_t, kDistSymbols> t{};
    for (unsigned s = 0; s < 30; ++s) t[s] = make_entry(base[s], s < 4 ? 0 : s / 2 - 1, 0);
    t[30] = t[31] = make_entry(0, 0, kInvalid);
    return t;
}();

constexpr std::array<std::uint32_t, kPrecodeSymbols> kPrecodeEntries = [] {
    std::array<std::uint32_t, kPrecodeSymbols> t{};
    for (unsigned s = 0; s < kPrecodeSymbols; ++s) t[s] = make_entry(s, 0, 0);
    return t;
}();

constexpr std::uint32_t reverse_bits(std::uint32_t code, unsigned len) {
    std::uint32_t r = 0;
    for (unsigned i = 0; i < len; ++i, code >>= 1) r = (r << 1) | (code & 1);
    return r;
}

// Builds a two-level lookup table for the canonical Huffman code given by `lengths`, indexed by
// the next input bits (LSB first). Returns false if the code lengths are over-subscribed.
// Codewords missing from an incomplete code decode to an invalid entry.
bool build_table(std::span<const std::uint8_t> lengths, std::span<const std::uint32_t> symbol_entries,
                 unsigned root_bits, std::span<std::uint32_t> table) {
    std::array<unsigned, kMaxCodeLen + 1> count{};
    for (const auto len : lengths) ++count[len];
    count[0] = 0;

    int left = 1;
    unsigned max_len = 0;
    for (unsigned len = 1; len <= kMaxCodeLen; ++len) {
        left = (left << 1) - static_cast<int>(count[len]);
        if (left < 0) return false;
        if (count[len]) max_len = len;
    }

    // Symbols ordered by (code length, symbol): the canonical code assignment order.
    std::array<unsigned, kMaxCodeLen + 2> offset{};
    for (unsigned len = 1; len <= kMaxCodeLen; ++len) offset[len + 1] = offset[len] + count[len];
    const unsigned num_codes = offset[kMaxCodeLen + 1];
    std::array<std::uint16_t, kLitLenSymbols> sorted{};
    for (unsigned s = 0; s < lengths.size(); ++s)
        if (lengths[s]) sorted[offset[lengths[s]]++] = static_cast<std::uint16_t>(s);

    const std::uint32_t invalid = make_entry(0, 0, kInvalid);
    const std::size_t root_size = std::size_t{1} << root_bits;
    std::fill_n(table.begin(), root_size, invalid);

    std::array<unsigned, kMaxCodeLen + 1> remaining = count;
    std::size_t next_free = root_size;
    std::uint32_t code = 0;  // canonical codeword (MSB-first) of the current symbol
    unsigned code_len = 0;
    std::size_t sub_offset = 0;
    unsigned sub_bits = 0;
    std::size_t sub_prefix = ~std::size_t{0};
    for (unsigned i = 0; i < num_codes; ++i) {
        const unsigned sym = sorted[i];
        const unsigned len = lengths[sym];
        if (i > 0) code = (code + 1) << (len - code_len);
        code_len = len;
        const std::size_t reversed = reverse_bits(code, len);
        const std::uint32_t entry = symbol_entries[sym];

        if (len <= root_bits) {
            for (std::size_t j = reversed; j < root_size; j += std::size_t{1} << len) table[j] = entry | len;
        } else {
            const std::size_t prefix = reversed & (root_size - 1);
            if (prefix != sub_prefix) {
                // Size the subtable to hold every remaining code that shares this prefix.
                sub_bits = len - root_bits;
                int room = 1 << sub_bits;
                while (sub_bits + root_bits < max_len) {
                    room -= static_cast<int>(remaining[sub_bits + root_bits]);
                    if (room <= 0) break;
                    ++sub_bits;
                    room <<= 1;
                }
                sub_offset = next_free;
                next_free += std::size_t{1} << sub_bits;
                if (next_free > table.size()) return false;
                std::fill_n(table.begin() + static_cast<std::ptrdiff_t>(sub_offset), std::size_t{1} << sub_bits,
                            invalid);
                table[prefix] = make_entry(static_cast<std::uint32_t>(sub_offset), 0, kSubtable) | sub_bits;
                sub_prefix = prefix;
            }
            const unsigned sub_len = len - root_bits;
            for (std::size_t j = reversed >> root_bits; j < (std::size_t{1} << sub_bits);
                 j += std::size_t{1} << sub_len)
                table[sub_offset + j] = entry | sub_len;
        }
        --remaining[len];
    }
    return true;
}

struct FixedTables {
    std::array<std::uint32_t, kLitLenTableSize> litlen{};
    std::array<std::uint32_t, kDistTableSize> dist{};

    FixedTables() {
        std::array<std::uint8_t, kLitLenSymbols> ll{};
        std::fill(ll.begin(), ll.begin() + 144, 8);
        std::fill(ll.begin() + 144, ll.begin() + 256, 9);
        std::fill(ll.begin() + 256, ll.begin() + 280, 7);
        std::fill(ll.begin() + 280, ll.end(), 8);
        std::array<std::uint8_t, kDistSymbols> d{};
        d.fill(5);
        build_table(ll, kLitLenEntries, kLitLenRootBits, litlen);
        build_table(d, kDistEntries, kDistRootBits, dist);
    }
};

inline std::uint64_t load_le64(const std::uint8_t* p) {
    std::uint64_t v = 0;
    for (int i = 7; i >= 0; --i) v = (v << 8) | p[i];  // compiles to a single load on little-endian targets
    return v;
}

class Inflater {
public:
    explicit Inflater(std::span<const std::uint8_t> in) : in_(in) {
        out_.resize(std::max<std::size_t>(in.size() * 4, std::size_t{1} << 16));
    }

    std::optional<std::vector<std::uint8_t>> run() {
        bool final_block = false;
        do {
            if (!refill()) return std::nullopt;
            final_block = take(1) != 0;
            bool ok = false;
            switch (take(2)) {
                case 0: ok = stored_block(); break;
                case 1: {
                    static const FixedTables fixed;
                    ok = huffman_block(fixed.litlen.data(), fixed.dist.data());
                    break;
                }
                case 2: ok = dynamic_block(); break;
                default: return std::nullopt;
            }
            if (!ok) return std::nullopt;
        } while (!final_block);

        // Zero bytes stand in for input past the end; reject the stream if any of them were consumed.
        if (pos_ * 8 - bit_count_ > in_.size() * 8) return std::nullopt;
        out_.resize(out_pos_);
        return std::move(out_);
    }

private:
    // Room kept past the write position so a match can be copied in whole 8-byte words.
    static constexpr std::size_t kSlack = 258 + 16;

    std::span<const std::uint8_t> in_;
    std::size_t pos_ = 0;  // next input byte to load into the bit buffer (may run past the end)
    std::uint64_t bits_ = 0;
    unsigned bit_count_ = 0;
    std::vector<std::uint8_t> out_;
    std::size_t out_pos_ = 0;

    // Ensures at least 56 bits are buffered. Fails only once the stream has certainly run out.
    [[gnu::always_inline]] bool refill() {
        if (pos_ + 8 <= in_.size()) [[likely]] {
            bits_ |= load_le64(in_.data() + pos_) << bit_count_;
            pos_ += (63 - bit_count_) >> 3;
            bit_count_ |= 56;
            return true;
        }
        return refill_slow();
    }

    [[gnu::noinline]] bool refill_slow() {
        bits_ &= (std::uint64_t{1} << bit_count_) - 1;
        while (bit_count_ < 56) {
            const std::uint64_t byte = pos_ < in_.size() ? in_[pos_] : 0;
            bits_ |= byte << bit_count_;
            bit_count_ += 8;
            ++pos_;
        }
        // Over 8 bytes of padding means more bits were consumed than the input holds.
        return pos_ <= in_.size() + 8;
    }

    [[gnu::always_inline]] void drop(unsigned n) {
        bits_ >>= n;
        bit_count_ -= n;
    }

    // Removes and returns the next n bits (n <= 32); the caller must have refilled.
    [[gnu::always_inline]] std::uint32_t take(unsigned n) {
        const auto v = static_cast<std::uint32_t>(bits_ & ((std::uint64_t{1} << n) - 1));
        drop(n);
        return v;
    }

    [[gnu::always_inline]] std::uint32_t decode(const std::uint32_t* table, unsigned root_bits) {
        std::uint32_t e = table[bits_ & ((std::uint64_t{1} << root_bits) - 1)];
        if (e & kSubtable) [[unlikely]] {
            drop(root_bits);
            e = table[entry_value(e) + (bits_ & ((std::uint64_t{1} << entry_bits(e)) - 1))];
        }
        drop(entry_bits(e));
        return e;
    }

    void ensure_output(std::size_t n) {
        if (out_.size() - out_pos_ < n) out_.resize(std::max(out_.size() * 2, out_pos_ + n));
    }

    bool stored_block() {
        drop(bit_count_ & 7);
        const std::uint32_t len = take(16);
        const std::uint32_t nlen = take(16);
        // Hand the whole bytes still buffered back to the input.
        const std::size_t start = pos_ - bit_count_ / 8;
        bits_ = 0;
        bit_count_ = 0;
        if (start > in_.size()) return false;  // the header itself was cut off
        if (len != (~nlen & 0xFFFF)) return false;
        if (in_.size() - start < len) return false;
        ensure_output(len + kSlack);
        std::memcpy(out_.data() + out_pos_, in_.data() + start, len);
        out_pos_ += len;
        pos_ = start + len;
        return true;
    }

    bool dynamic_block() {
        const unsigned hlit = take(5) + 257;
        const unsigned hdist = take(5) + 1;
        const unsigned hclen = take(4) + 4;

        static constexpr std::array<std::uint8_t, kPrecodeSymbols> kOrder{16, 17, 18, 0, 8,  7, 9,  6, 10, 5,
                                                                          11, 4,  12, 3, 13, 2, 14, 1, 15};
        std::array<std::uint8_t, kPrecodeSymbols> precode_lengths{};
        for (unsigned i = 0; i < hclen; ++i) {
            if (!refill()) return false;
            precode_lengths[kOrder[i]] = static_cast<std::uint8_t>(take(3));
        }
        std::array<std::uint32_t, kPrecodeTableSize> precode;
        if (!build_table(precode_lengths, kPrecodeEntries, kPrecodeRootBits, precode)) return false;

        // Literal/length and distance code lengths form one sequence; repeats may cross between them.
        std::array<std::uint8_t, kLitLenSymbols + kDistSymbols> lengths{};
        const unsigned total = hlit + hdist;
        for (unsigned i = 0; i < total;) {
            if (!refill()) return false;
            const std::uint32_t e = precode[bits_ & (kPrecodeTableSize - 1)];
            if (e & kInvalid) return false;
            drop(entry_bits(e));
            const unsigned sym = entry_value(e);
            if (sym < 16) {
                lengths[i++] = static_cast<std::uint8_t>(sym);
                continue;
            }
            std::uint8_t value = 0;
            unsigned repeat;
            if (sym == 16) {
                if (i == 0) return false;
                value = lengths[i - 1];
                repeat = 3 + take(2);
            } else if (sym == 17) {
                repeat = 3 + take(3);
            } else {
                repeat = 11 + take(7);
            }
            if (repeat > total - i) return false;
            std::fill_n(lengths.begin() + i, repeat, value);
            i += repeat;
        }

        std::array<std::uint32_t, kLitLenTableSize> litlen;
        std::array<std::uint32_t, kDistTableSize> dist;
        const std::span<const std::uint8_t> all(lengths);
        if (!build_table(all.first(hlit), kLitLenEntries, kLitLenRootBits, litlen)) return false;
        if (!build_table(all.subspan(hlit, hdist), kDistEntries, kDistRootBits, dist)) return false;
        return huffman_block(litlen.data(), dist.data());
    }

    // Decodes symbols until end of block. A refill buffers at least 56 bits: enough for a length
    // code with its extra bits (15 + 5) followed by a distance code with its extra bits (15 + 13).
    bool huffman_block(const std::uint32_t* litlen, const std::uint32_t* dist) {
        ensure_output(kSlack);
        std::uint8_t* out = out_.data();
        std::size_t op = out_pos_;
        std::size_t limit = out_.size() - kSlack;
        for (;;) {
            if (op > limit) [[unlikely]] {
                out_pos_ = op;
                ensure_output(kSlack + 1);
                out = out_.data();
                limit = out_.size() - kSlack;
            }
            if (!refill()) [[unlikely]] return false;
            std::uint32_t e = decode(litlen, kLitLenRootBits);
            if (e & kLiteral) {
                out[op++] = static_cast<std::uint8_t>(entry_value(e));
                // At least 41 bits remain, enough for a second literal without refilling.
                e = decode(litlen, kLitLenRootBits);
                if (e & kLiteral) {
                    out[op++] = static_cast<std::uint8_t>(entry_value(e));
                    continue;
                }
                if (!refill()) [[unlikely]] return false;
            }
            if (e & (kEndOfBlock | kInvalid)) [[unlikely]] {
                if (e & kInvalid) return false;
                break;
            }
            const std::size_t length = entry_value(e) + take(entry_extra(e));

            const std::uint32_t d = decode(dist, kDistRootBits);
            if (d & kInvalid) [[unlikely]] return false;
            const std::size_t distance = entry_value(d) + take(entry_extra(d));
            if (distance > op) [[unlikely]] return false;

            std::uint8_t* dst = out + op;
            const std::uint8_t* src = dst - distance;
            op += length;
            if (distance >= 8) {
                // Whole-word copies; may write up to 7 bytes past the match into the slack.
                std::uint8_t* const end = dst + length;
                do {
                    std::memcpy(dst, src, 8);
                    dst += 8;
                    src += 8;
                } while (dst < end);
            } else if (distance == 1) {
                std::memset(dst, *src, length);
            } else {
                for (std::size_t k = 0; k < length; ++k) dst[k] = src[k];
            }
        }
        out_pos_ = op;
        return true;
    }
};

}  // namespace

// The decompressed bytes, or nothing if the stream is malformed.
std::optional<std::vector<std::uint8_t>> inflate(std::span<const std::uint8_t> stream) {
    return Inflater(stream).run();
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
