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
#include <bit>
#include <cstring>
#include <memory>

namespace {

// Decode-table entry layout (32 bits):
//   bits  0..7   number of bits to consume at this table level
//   bits  8..11  extra-bit count (length/distance) or subtable index width
//   bits 12..15  flags
//   bits 16..31  value: literal byte, length/distance base, or subtable offset
namespace entry {
constexpr std::uint32_t kLiteral = 1u << 12;
constexpr std::uint32_t kEndOfBlock = 1u << 13;
constexpr std::uint32_t kSubtable = 1u << 14;
constexpr std::uint32_t kInvalid = 1u << 15;
constexpr std::uint32_t kSpecial = kEndOfBlock | kSubtable | kInvalid;

constexpr std::uint32_t make(std::uint32_t value, std::uint32_t extra, std::uint32_t flags) {
    return (value << 16) | (extra << 8) | flags;
}
constexpr unsigned bits(std::uint32_t e) { return e & 0xFF; }
constexpr unsigned extra(std::uint32_t e) { return (e >> 8) & 0xF; }
constexpr unsigned value(std::uint32_t e) { return e >> 16; }
}  // namespace entry

constexpr unsigned kMaxCodeLen = 15;
constexpr unsigned kLitLenRootBits = 11;
constexpr unsigned kDistRootBits = 8;
constexpr unsigned kCodeLenRootBits = 7;
constexpr std::size_t kNumLitLen = 288;
constexpr std::size_t kNumDist = 32;
constexpr std::size_t kNumCodeLen = 19;
constexpr std::size_t kMaxMatch = 258;
constexpr std::size_t kCopySlack = 32;  // match copies may overrun their end by up to 15 bytes

// Every subtable is owned by at least one symbol and holds at most 2^(15 - root) entries.
constexpr std::size_t kLitLenTableSize = (1u << kLitLenRootBits) + kNumLitLen * (1u << (kMaxCodeLen - kLitLenRootBits));
constexpr std::size_t kDistTableSize = (1u << kDistRootBits) + kNumDist * (1u << (kMaxCodeLen - kDistRootBits));
constexpr std::size_t kCodeLenTableSize = 1u << kCodeLenRootBits;

constexpr std::array<std::uint16_t, 29> kLengthBase{3,  4,  5,  6,  7,  8,  9,  10, 11,  13,  15,  17,  19,  23, 27,
                                                    31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258};
constexpr std::array<std::uint8_t, 29> kLengthExtra{0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2,
                                                    2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0};
constexpr std::array<std::uint16_t, 30> kDistBase{1,    2,    3,    4,    5,    7,    9,    13,    17,    25,
                                                  33,   49,   65,   97,   129,  193,  257,  385,   513,   769,
                                                  1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577};
constexpr std::array<std::uint8_t, 30> kDistExtra{0, 0, 0, 0, 1, 1, 2, 2,  3,  3,  4,  4,  5,  5,  6,
                                                  6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13};
constexpr std::array<std::uint8_t, kNumCodeLen> kCodeLenOrder{16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15};

constexpr auto kLitLenSymbols = [] {
    std::array<std::uint32_t, kNumLitLen> s{};
    for (std::uint32_t i = 0; i < 256; ++i) s[i] = entry::make(i, 0, entry::kLiteral);
    s[256] = entry::make(0, 0, entry::kEndOfBlock);
    for (std::size_t i = 0; i < kLengthBase.size(); ++i) s[257 + i] = entry::make(kLengthBase[i], kLengthExtra[i], 0);
    s[286] = s[287] = entry::make(0, 0, entry::kInvalid);
    return s;
}();

constexpr auto kDistSymbols = [] {
    std::array<std::uint32_t, kNumDist> s{};
    for (std::size_t i = 0; i < kDistBase.size(); ++i) s[i] = entry::make(kDistBase[i], kDistExtra[i], 0);
    s[30] = s[31] = entry::make(0, 0, entry::kInvalid);
    return s;
}();

constexpr auto kCodeLenSymbols = [] {
    std::array<std::uint32_t, kNumCodeLen> s{};
    for (std::uint32_t i = 0; i < kNumCodeLen; ++i) s[i] = entry::make(i, 0, 0);
    return s;
}();

constexpr std::uint32_t reverse_bits(std::uint32_t code, unsigned len) {
    std::uint32_t r = 0;
    for (unsigned i = 0; i < len; ++i, code >>= 1) r = (r << 1) | (code & 1);
    return r;
}

// Builds a two-level decode table (indexed by LSB-first input bits) for the canonical Huffman code
// given by `lens`. Slots no code reaches (incomplete codes) decode as invalid.
// Returns false if the code is over-subscribed.
bool build_table(std::span<const std::uint8_t> lens, std::span<const std::uint32_t> symbols, unsigned root,
                 std::span<std::uint32_t> table) {
    std::array<unsigned, kMaxCodeLen + 1> count{};
    for (auto len : lens) ++count[len];
    count[0] = 0;

    int left = 1;
    for (unsigned len = 1; len <= kMaxCodeLen; ++len) {
        left = (left << 1) - static_cast<int>(count[len]);
        if (left < 0) return false;
    }

    // Symbols in canonical order (by code length, then symbol value) with their MSB-first codes.
    std::array<unsigned, kMaxCodeLen + 2> offset{};
    for (unsigned len = 1; len <= kMaxCodeLen; ++len) offset[len + 1] = offset[len] + count[len];
    const unsigned total = offset[kMaxCodeLen + 1];
    std::array<std::uint16_t, kNumLitLen> sorted{};
    for (std::size_t sym = 0; sym < lens.size(); ++sym)
        if (lens[sym]) sorted[offset[lens[sym]]++] = static_cast<std::uint16_t>(sym);

    std::array<std::uint16_t, kNumLitLen> codes{};
    {
        std::uint32_t code = 0;
        unsigned prev_len = 0;
        for (unsigned i = 0; i < total; ++i) {
            const unsigned len = lens[sorted[i]];
            code <<= len - prev_len;
            prev_len = len;
            codes[i] = static_cast<std::uint16_t>(code++);
        }
    }

    const std::size_t root_size = std::size_t{1} << root;
    const std::uint32_t invalid = entry::make(0, 0, entry::kInvalid);
    std::fill_n(table.begin(), root_size, invalid);

    std::size_t next_sub = root_size;
    std::size_t sub_base = 0;
    std::uint32_t cur_prefix = ~0u;

    for (unsigned i = 0; i < total; ++i) {
        const unsigned sym = sorted[i];
        const unsigned len = lens[sym];
        const std::uint32_t rev = reverse_bits(codes[i], len);
        if (len <= root) {
            const std::uint32_t e = symbols[sym] | len;
            for (std::size_t idx = rev; idx < root_size; idx += std::size_t{1} << len) table[idx] = e;
            continue;
        }
        // Long code: lives in a subtable selected by its first `root` bits. Codes sharing that
        // prefix are contiguous in canonical order; the last of them is the longest.
        const std::uint32_t prefix = codes[i] >> (len - root);
        if (prefix != cur_prefix) {
            cur_prefix = prefix;
            unsigned j = i;
            while (j + 1 < total && (codes[j + 1] >> (lens[sorted[j + 1]] - root)) == prefix) ++j;
            const unsigned sub_bits = lens[sorted[j]] - root;
            sub_base = next_sub;
            next_sub += std::size_t{1} << sub_bits;
            std::fill_n(table.begin() + static_cast<std::ptrdiff_t>(sub_base), std::size_t{1} << sub_bits, invalid);
            table[rev & (root_size - 1)] =
                entry::make(static_cast<std::uint32_t>(sub_base), sub_bits, entry::kSubtable) | root;
        }
        const unsigned sub_bits = entry::extra(table[rev & (root_size - 1)]);
        const std::uint32_t e = symbols[sym] | (len - root);
        for (std::size_t idx = rev >> root; idx < (std::size_t{1} << sub_bits); idx += std::size_t{1} << (len - root))
            table[sub_base + idx] = e;
    }
    return true;
}

// LSB-first bit reader. Past the end of the input it supplies zero bytes; the caller detects
// overruns by comparing consumed() against the input size.
struct BitReader {
    const std::uint8_t* data;
    std::size_t size;
    std::size_t pos = 0;     // next byte to load
    std::uint64_t buf = 0;   // valid bits are the low `count`; bits above are zero or future input
    unsigned count = 0;

    static std::uint64_t load_le64(const std::uint8_t* p) {
        std::uint64_t v;
        std::memcpy(&v, p, sizeof v);
        if constexpr (std::endian::native == std::endian::big) {
            std::uint64_t r = 0;
            for (int i = 0; i < 8; ++i, v >>= 8) r = (r << 8) | (v & 0xFF);
            v = r;
        }
        return v;
    }

    // Ensures at least 56 valid bits.
    [[gnu::always_inline]] void refill() {
        if (pos + 8 <= size) [[likely]] {
            buf |= load_le64(data + pos) << count;
            pos += (63 - count) >> 3;
            count |= 56;
        } else {
            while (count < 56) {
                const std::uint64_t byte = pos < size ? data[pos] : 0;
                buf |= byte << count;
                ++pos;
                count += 8;
            }
        }
    }

    [[gnu::always_inline]] std::uint32_t peek(unsigned n) const {
        return static_cast<std::uint32_t>(buf & ((std::uint64_t{1} << n) - 1));
    }
    [[gnu::always_inline]] void consume(unsigned n) {
        buf >>= n;
        count -= n;
    }
    // Requires n <= count.
    [[gnu::always_inline]] std::uint32_t take(unsigned n) {
        const std::uint32_t v = peek(n);
        consume(n);
        return v;
    }
    // Refills if needed; n <= 32.
    std::uint32_t read(unsigned n) {
        if (count < n) refill();
        return take(n);
    }

    std::size_t consumed_bits() const { return pos * 8 - count; }
    bool overrun() const { return consumed_bits() > size * 8; }
    // Cheap check that guarantees termination on truncated input: true only once well past the end.
    bool far_past_end() const { return pos > size + 16; }

    // Discards bits up to the next byte boundary and empties the buffer.
    void align_to_byte() {
        pos = (consumed_bits() + 7) / 8;
        buf = 0;
        count = 0;
    }
};

class Inflater {
public:
    explicit Inflater(std::span<const std::uint8_t> input) : in_{input.data(), input.size()} {
        out_.resize(std::max<std::size_t>(input.size() * 4, 1 << 16));
    }

    std::optional<std::vector<std::uint8_t>> run() {
        bool final_block = false;
        do {
            final_block = in_.read(1) != 0;
            bool ok = false;
            switch (in_.read(2)) {
                case 0: ok = stored_block(); break;
                case 1: ok = load_fixed_tables() && huffman_block(); break;
                case 2: ok = load_dynamic_tables() && huffman_block(); break;
                default: return std::nullopt;
            }
            if (!ok || in_.overrun()) return std::nullopt;
        } while (!final_block);
        out_.resize(size_);
        return std::move(out_);
    }

private:
    BitReader in_;
    std::vector<std::uint8_t> out_;  // capacity is out_.size(); bytes produced is size_
    std::size_t size_ = 0;
    bool fixed_loaded_ = false;
    std::array<std::uint32_t, kLitLenTableSize> litlen_{};
    std::array<std::uint32_t, kDistTableSize> dist_{};

    void reserve_output(std::size_t extra) {
        if (out_.size() - size_ >= extra) return;
        out_.resize(std::max(out_.size() * 2, size_ + extra));
    }

    bool stored_block() {
        in_.align_to_byte();
        const std::uint8_t* p = in_.data;
        std::size_t pos = in_.pos;
        if (pos > in_.size || in_.size - pos < 4) return false;
        const unsigned len = p[pos] | (p[pos + 1] << 8);
        const unsigned nlen = p[pos + 2] | (p[pos + 3] << 8);
        if (len != (~nlen & 0xFFFFu)) return false;
        pos += 4;
        if (in_.size - pos < len) return false;
        reserve_output(len + kCopySlack);
        std::memcpy(out_.data() + size_, p + pos, len);
        size_ += len;
        in_.pos = pos + len;
        return true;
    }

    bool load_fixed_tables() {
        if (fixed_loaded_) return true;
        std::array<std::uint8_t, kNumLitLen> lit{};
        std::fill(lit.begin(), lit.begin() + 144, 8);
        std::fill(lit.begin() + 144, lit.begin() + 256, 9);
        std::fill(lit.begin() + 256, lit.begin() + 280, 7);
        std::fill(lit.begin() + 280, lit.end(), 8);
        std::array<std::uint8_t, kNumDist> dist{};
        dist.fill(5);
        build_table(lit, kLitLenSymbols, kLitLenRootBits, litlen_);
        build_table(dist, kDistSymbols, kDistRootBits, dist_);
        fixed_loaded_ = true;
        return true;
    }

    bool load_dynamic_tables() {
        fixed_loaded_ = false;
        in_.refill();
        const unsigned hlit = in_.take(5) + 257;
        const unsigned hdist = in_.take(5) + 1;
        const unsigned hclen = in_.take(4) + 4;

        std::array<std::uint8_t, kNumCodeLen> cl_lens{};
        for (unsigned i = 0; i < hclen; ++i) cl_lens[kCodeLenOrder[i]] = static_cast<std::uint8_t>(in_.read(3));
        std::array<std::uint32_t, kCodeLenTableSize> cl_table{};
        if (!build_table(cl_lens, kCodeLenSymbols, kCodeLenRootBits, cl_table)) return false;

        std::array<std::uint8_t, kNumLitLen + kNumDist> lens{};
        const unsigned total = hlit + hdist;
        for (unsigned i = 0; i < total;) {
            in_.refill();  // >= 56 bits: code (<= 7) plus repeat bits (<= 7)
            const std::uint32_t e = cl_table[in_.peek(kCodeLenRootBits)];
            if (e & entry::kInvalid) return false;
            in_.consume(entry::bits(e));
            const unsigned sym = entry::value(e);
            if (sym < 16) {
                lens[i++] = static_cast<std::uint8_t>(sym);
                continue;
            }
            std::uint8_t fill = 0;
            unsigned repeat = 0;
            if (sym == 16) {
                if (i == 0) return false;
                fill = lens[i - 1];
                repeat = 3 + in_.take(2);
            } else if (sym == 17) {
                repeat = 3 + in_.take(3);
            } else {
                repeat = 11 + in_.take(7);
            }
            if (repeat > total - i) return false;
            std::fill_n(lens.begin() + i, repeat, fill);
            i += repeat;
        }
        if (in_.overrun()) return false;

        const std::span<const std::uint8_t> all{lens.data(), total};
        return build_table(all.first(hlit), kLitLenSymbols, kLitLenRootBits, litlen_) &&
               build_table(all.subspan(hlit), kDistSymbols, kDistRootBits, dist_);
    }

    // Decodes symbols until end-of-block. Hot loop: state is kept in locals so that byte stores
    // to the output cannot force reloads of the bit reader.
    bool huffman_block() {
        BitReader br = in_;
        const std::uint32_t* const lt = litlen_.data();
        const std::uint32_t* const dt = dist_.data();
        constexpr std::uint32_t lit_mask = (1u << kLitLenRootBits) - 1;
        constexpr std::uint32_t dist_mask = (1u << kDistRootBits) - 1;

        std::uint8_t* out = out_.data();
        std::size_t n = size_;
        std::size_t cap = out_.size();
        bool ok = true;

        for (;;) {
            if (cap - n < kMaxMatch + kCopySlack) [[unlikely]] {
                size_ = n;
                reserve_output(kMaxMatch + kCopySlack);
                out = out_.data();
                cap = out_.size();
            }
            // 56 bits cover the worst case: 15 (litlen) + 5 (length extra) + 15 (dist) + 13 (dist extra).
            br.refill();
            if (br.far_past_end()) [[unlikely]] {
                ok = false;
                break;
            }

            std::uint32_t e = lt[br.buf & lit_mask];
            if (e & entry::kSubtable) [[unlikely]] {
                br.consume(kLitLenRootBits);
                e = lt[entry::value(e) + br.peek(entry::extra(e))];
            }
            br.consume(entry::bits(e));

            if (e & entry::kLiteral) {
                out[n++] = static_cast<std::uint8_t>(entry::value(e));
                continue;
            }
            if (e & entry::kSpecial) [[unlikely]] {
                ok = (e & entry::kEndOfBlock) != 0;
                break;
            }
            const unsigned length = entry::value(e) + br.take(entry::extra(e));

            std::uint32_t d = dt[br.buf & dist_mask];
            if (d & entry::kSubtable) [[unlikely]] {
                br.consume(kDistRootBits);
                d = dt[entry::value(d) + br.peek(entry::extra(d))];
            }
            br.consume(entry::bits(d));
            if (d & entry::kInvalid) [[unlikely]] {
                ok = false;
                break;
            }
            const std::size_t distance = entry::value(d) + br.take(entry::extra(d));
            if (distance > n) [[unlikely]] {
                ok = false;
                break;
            }

            std::uint8_t* dst = out + n;
            const std::uint8_t* src = dst - distance;
            std::uint8_t* const end = dst + length;
            n += length;
            if (distance >= 16) {
                do {
                    std::memcpy(dst, src, 16);
                    dst += 16;
                    src += 16;
                } while (dst < end);
            } else if (distance >= 8) {
                do {
                    std::memcpy(dst, src, 8);
                    dst += 8;
                    src += 8;
                } while (dst < end);
            } else if (distance == 1) {
                std::memset(dst, *src, length);
            } else {
                do {
                    *dst++ = *src++;
                } while (dst < end);
            }
        }

        size_ = n;
        in_ = br;
        return ok;
    }
};

}  // namespace

// The decompressed bytes, or nothing if the stream is malformed.
std::optional<std::vector<std::uint8_t>> inflate(std::span<const std::uint8_t> stream) {
    auto inflater = std::make_unique<Inflater>(stream);  // ~44 KiB of decode tables: keep them off the stack
    return inflater->run();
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
