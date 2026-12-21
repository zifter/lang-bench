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
#include <memory>

namespace {

// A decode-table entry packs, from the low bits up:
//   [0..7]   number of bits this table level consumes,
//   [8..11]  kind flags (zero for a length or distance code),
//   [12..15] extra bits to read after the code (or subtable index bits),
//   [16..31] literal byte, length/distance base, or subtable offset.
namespace entry {
constexpr std::uint32_t kLiteral = 0x100;
constexpr std::uint32_t kEndOfBlock = 0x200;
constexpr std::uint32_t kSubtable = 0x400;
constexpr std::uint32_t kInvalid = 0x800;
constexpr std::uint32_t kSpecial = kEndOfBlock | kInvalid;

constexpr std::uint32_t make(std::uint32_t value, std::uint32_t extra, std::uint32_t flags) {
    return (value << 16) | (extra << 12) | flags;
}
constexpr std::uint32_t bits(std::uint32_t e) { return e & 0xFF; }
constexpr std::uint32_t extra(std::uint32_t e) { return (e >> 12) & 0xF; }
constexpr std::uint32_t value(std::uint32_t e) { return e >> 16; }
}  // namespace entry

constexpr unsigned kMaxCodeLen = 15;
constexpr unsigned kLitLenSymbols = 288;
constexpr unsigned kDistSymbols = 32;
constexpr unsigned kLitLenTableBits = 11;
constexpr unsigned kDistTableBits = 8;
constexpr unsigned kCodeLenTableBits = 7;

// Upper bounds: the primary table plus, at worst, one full-size subtable per symbol.
constexpr std::size_t kLitLenTableSize =
    (std::size_t{1} << kLitLenTableBits) + kLitLenSymbols * (std::size_t{1} << (kMaxCodeLen - kLitLenTableBits));
constexpr std::size_t kDistTableSize =
    (std::size_t{1} << kDistTableBits) + kDistSymbols * (std::size_t{1} << (kMaxCodeLen - kDistTableBits));
constexpr std::size_t kCodeLenTableSize = std::size_t{1} << kCodeLenTableBits;

constexpr std::array<std::uint16_t, 29> kLengthBase{3,  4,  5,  6,  7,  8,  9,  10, 11,  13,  15,  17,  19,  23, 27,
                                                    31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258};
constexpr std::array<std::uint8_t, 29> kLengthExtra{0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2,
                                                    2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0};
constexpr std::array<std::uint16_t, 30> kDistBase{1,   2,   3,   4,   5,   7,    9,    13,   17,   25,
                                                  33,  49,  65,  97,  129, 193,  257,  385,  513,  769,
                                                  1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577};
constexpr std::array<std::uint8_t, 30> kDistExtra{0, 0, 0, 0, 1, 1, 2, 2,  3,  3,  4,  4,  5,  5,  6,
                                                  6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13};
constexpr std::array<std::uint8_t, 19> kCodeLenOrder{16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15};

std::uint32_t litLenEntry(unsigned sym) {
    if (sym < 256) return entry::make(sym, 0, entry::kLiteral);
    if (sym == 256) return entry::make(0, 0, entry::kEndOfBlock);
    if (sym < 286) return entry::make(kLengthBase[sym - 257], kLengthExtra[sym - 257], 0);
    return entry::make(0, 0, entry::kInvalid);
}

std::uint32_t distEntry(unsigned sym) {
    if (sym < 30) return entry::make(kDistBase[sym], kDistExtra[sym], 0);
    return entry::make(0, 0, entry::kInvalid);
}

std::uint32_t codeLenEntry(unsigned sym) { return entry::make(sym, 0, 0); }

constexpr std::uint32_t reverseBits(std::uint32_t code, unsigned len) {
    std::uint32_t r = 0;
    for (unsigned i = 0; i < len; ++i, code >>= 1) r = (r << 1) | (code & 1);
    return r;
}

// Builds an LSB-first lookup table for the canonical Huffman code given by `lens`.
// Codes longer than `tableBits` go to subtables. Unused slots decode as invalid.
// Returns false if the code lengths are over-subscribed.
template <typename EntryFor>
bool buildTable(std::span<const std::uint8_t> lens, unsigned tableBits, std::span<std::uint32_t> table,
                EntryFor entryFor) {
    std::array<unsigned, kMaxCodeLen + 1> count{};
    for (auto len : lens) ++count[len];
    count[0] = 0;

    int left = 1;
    for (unsigned len = 1; len <= kMaxCodeLen; ++len) {
        left = (left << 1) - static_cast<int>(count[len]);
        if (left < 0) return false;
    }

    std::array<unsigned, kMaxCodeLen + 2> offset{};
    for (unsigned len = 1; len <= kMaxCodeLen; ++len) offset[len + 1] = offset[len] + count[len];
    std::array<std::uint16_t, kLitLenSymbols> sorted{};
    for (unsigned sym = 0; sym < lens.size(); ++sym)
        if (lens[sym]) sorted[offset[lens[sym]]++] = static_cast<std::uint16_t>(sym);
    const unsigned used = offset[kMaxCodeLen];  // after the loop, offset[15] is the end of length-15 codes

    const std::size_t primarySize = std::size_t{1} << tableBits;
    const std::uint32_t invalid = entry::make(0, 0, entry::kInvalid);
    std::fill_n(table.begin(), primarySize, invalid);

    struct Long {
        std::uint32_t code;
        unsigned len;
        unsigned sym;
    };
    std::array<Long, kLitLenSymbols> longCodes;
    unsigned numLong = 0;

    std::uint32_t code = 0;
    unsigned prevLen = 0;
    for (unsigned i = 0; i < used; ++i) {
        const unsigned sym = sorted[i];
        const unsigned len = lens[sym];
        code <<= (len - prevLen);
        prevLen = len;
        if (len <= tableBits) {
            const std::uint32_t e = entryFor(sym) | len;
            for (std::size_t j = reverseBits(code, len); j < primarySize; j += std::size_t{1} << len) table[j] = e;
        } else {
            longCodes[numLong++] = {code, len, sym};
        }
        ++code;
    }

    std::size_t next = primarySize;
    for (unsigned i = 0; i < numLong;) {
        const std::uint32_t prefix = longCodes[i].code >> (longCodes[i].len - tableBits);
        unsigned j = i;
        while (j < numLong && (longCodes[j].code >> (longCodes[j].len - tableBits)) == prefix) ++j;
        const unsigned subBits = longCodes[j - 1].len - tableBits;
        const std::size_t subSize = std::size_t{1} << subBits;
        table[reverseBits(prefix, tableBits)] =
            entry::make(static_cast<std::uint32_t>(next), subBits, entry::kSubtable) | tableBits;
        std::fill_n(table.begin() + static_cast<std::ptrdiff_t>(next), subSize, invalid);
        for (; i < j; ++i) {
            const unsigned rest = longCodes[i].len - tableBits;
            const std::uint32_t e = entryFor(longCodes[i].sym) | rest;
            const std::uint32_t low = longCodes[i].code & ((1u << rest) - 1);
            for (std::size_t k = reverseBits(low, rest); k < subSize; k += std::size_t{1} << rest)
                table[next + k] = e;
        }
        next += subSize;
    }
    return true;
}

struct Tables {
    std::array<std::uint32_t, kLitLenTableSize> litLen;
    std::array<std::uint32_t, kDistTableSize> dist;
};

const Tables& fixedTables() {
    static const Tables tables = [] {
        Tables t{};
        std::array<std::uint8_t, kLitLenSymbols> lit{};
        std::fill(lit.begin(), lit.begin() + 144, 8);
        std::fill(lit.begin() + 144, lit.begin() + 256, 9);
        std::fill(lit.begin() + 256, lit.begin() + 280, 7);
        std::fill(lit.begin() + 280, lit.end(), 8);
        std::array<std::uint8_t, kDistSymbols> dist;
        dist.fill(5);
        buildTable(lit, kLitLenTableBits, t.litLen, litLenEntry);
        buildTable(dist, kDistTableBits, t.dist, distEntry);
        return t;
    }();
    return tables;
}

// LSB-first bit reader. Bytes past the end of the input read as zeros, so the hot loop needs no
// bounds checks; callers detect truncation afterwards with overrun().
// A small value type so the decode loop can keep a copy in registers.
struct BitReader {
    const std::uint8_t* data;
    std::size_t size;
    std::size_t next = 0;  // next byte to load; may run past the end
    std::uint64_t buf = 0;
    unsigned count = 0;  // valid bits in buf

    static constexpr unsigned kMinAfterRefill = 56;

    // Ensures at least kMinAfterRefill valid bits.
    void refill() {
        if (next + 8 <= size) [[likely]] {
            std::uint64_t word;
            std::memcpy(&word, data + next, sizeof word);
            buf |= word << count;
            next += 7 - (count >> 3);
            count |= 56;
        } else {
            while (count <= 56) {
                const std::uint64_t byte = next < size ? data[next] : 0;
                buf |= byte << count;
                ++next;
                count += 8;
            }
        }
    }

    std::uint32_t peek(unsigned n) const { return static_cast<std::uint32_t>(buf & ((std::uint64_t{1} << n) - 1)); }
    void drop(unsigned n) {
        buf >>= n;
        count -= n;
    }
    std::uint32_t take(unsigned n) {
        const std::uint32_t v = peek(n);
        drop(n);
        return v;
    }

    // True if bits beyond the end of the input have been consumed.
    bool overrun() const { return next * 8 - count > size * 8; }
    // A cheap bound used inside loops: enough padding was loaded that some of it must be consumed.
    bool farPastEnd() const { return next > size + 16; }

    // Discards bits up to the next byte boundary and returns that byte position.
    std::size_t alignToByte() {
        drop(count & 7);
        const std::size_t at = next - count / 8;
        buf = 0;
        count = 0;
        next = at;
        return at;
    }
};

class Inflater {
public:
    explicit Inflater(std::span<const std::uint8_t> in) : bits_{in.data(), in.size()} {
        out_.resize(std::max<std::size_t>(in.size() * 4, std::size_t{1} << 16));
    }

    std::optional<std::vector<std::uint8_t>> run() {
        bool final = false;
        while (!final) {
            bits_.refill();
            final = bits_.take(1) != 0;
            bool ok = false;
            switch (bits_.take(2)) {
                case 0: ok = storedBlock(); break;
                case 1: ok = huffmanBlock(fixedTables()); break;
                case 2: ok = dynamicBlock(); break;
                default: break;
            }
            if (!ok || bits_.overrun()) return std::nullopt;
        }
        out_.resize(pos_);
        return std::move(out_);
    }

private:
    // Room for the longest match plus the overshoot of chunked copies.
    static constexpr std::size_t kSlack = 512;

    void grow(std::size_t needed) { out_.resize(std::max(out_.size() * 2, pos_ + needed)); }

    bool storedBlock() {
        std::size_t at = bits_.alignToByte();
        const std::size_t size = bits_.size;
        if (at > size || size - at < 4) return false;
        const unsigned len = bits_.data[at] | (bits_.data[at + 1] << 8);
        const unsigned nlen = bits_.data[at + 2] | (bits_.data[at + 3] << 8);
        if ((len ^ 0xFFFFu) != nlen) return false;
        at += 4;
        if (len > size - at) return false;
        if (out_.size() - pos_ < len + kSlack) grow(len + kSlack);
        std::memcpy(out_.data() + pos_, bits_.data + at, len);
        pos_ += len;
        bits_.next = at + len;
        return true;
    }

    bool dynamicBlock() {
        const unsigned hlit = bits_.take(5) + 257;
        const unsigned hdist = bits_.take(5) + 1;
        const unsigned hclen = bits_.take(4) + 4;

        std::array<std::uint8_t, 19> codeLenLens{};
        for (unsigned i = 0; i < hclen; ++i) {
            if (bits_.count < 3) bits_.refill();
            codeLenLens[kCodeLenOrder[i]] = static_cast<std::uint8_t>(bits_.take(3));
        }
        std::array<std::uint32_t, kCodeLenTableSize> codeLenTable;
        if (!buildTable(codeLenLens, kCodeLenTableBits, codeLenTable, codeLenEntry)) return false;

        std::array<std::uint8_t, kLitLenSymbols + kDistSymbols> lens{};
        const unsigned total = hlit + hdist;
        for (unsigned i = 0; i < total;) {
            if (bits_.farPastEnd()) return false;
            bits_.refill();  // a code (<= 7 bits) plus its repeat field (<= 7 bits)
            const std::uint32_t e = codeLenTable[bits_.peek(kCodeLenTableBits)];
            if (e & entry::kInvalid) return false;
            bits_.drop(entry::bits(e));
            const unsigned sym = entry::value(e);
            if (sym < 16) {
                lens[i++] = static_cast<std::uint8_t>(sym);
                continue;
            }
            std::uint8_t fill = 0;
            unsigned repeat;
            if (sym == 16) {
                if (i == 0) return false;
                fill = lens[i - 1];
                repeat = 3 + bits_.take(2);
            } else if (sym == 17) {
                repeat = 3 + bits_.take(3);
            } else {
                repeat = 11 + bits_.take(7);
            }
            if (repeat > total - i) return false;
            std::fill_n(lens.begin() + i, repeat, fill);
            i += repeat;
        }
        if (bits_.overrun()) return false;

        auto tables = std::make_unique_for_overwrite<Tables>();
        const std::span<const std::uint8_t> all(lens);
        if (!buildTable(all.first(hlit), kLitLenTableBits, tables->litLen, litLenEntry)) return false;
        if (!buildTable(all.subspan(hlit, hdist), kDistTableBits, tables->dist, distEntry)) return false;
        return huffmanBlock(*tables);
    }

    bool huffmanBlock(const Tables& t) {
        // Work on local copies: stores through the byte output pointer would otherwise force the
        // compiler to keep the bit reader and output position in memory.
        BitReader bits = bits_;
        std::uint8_t* out = out_.data();
        std::size_t pos = pos_;
        std::size_t capacity = out_.size();
        const std::uint32_t* const litLen = t.litLen.data();
        const std::uint32_t* const dist = t.dist.data();

        bool ok;
        for (;;) {
            // One refill covers a whole length/distance pair: 15 + 5 + 15 + 13 bits.
            if (bits.count < 48) {
                if (bits.farPastEnd()) [[unlikely]] {  // garbage past the end could decode forever
                    ok = false;
                    break;
                }
                bits.refill();
            }
            if (capacity - pos < kSlack) [[unlikely]] {
                pos_ = pos;
                grow(kSlack);
                out = out_.data();
                capacity = out_.size();
            }

            std::uint32_t e = litLen[bits.peek(kLitLenTableBits)];
            if (e & entry::kSubtable) [[unlikely]] {
                bits.drop(kLitLenTableBits);
                e = litLen[entry::value(e) + bits.peek(entry::extra(e))];
            }
            bits.drop(entry::bits(e));
            if (e & entry::kLiteral) {
                out[pos++] = static_cast<std::uint8_t>(entry::value(e));
                continue;
            }
            if (e & entry::kSpecial) [[unlikely]] {
                ok = (e & entry::kEndOfBlock) != 0;
                break;
            }
            const unsigned length = entry::value(e) + bits.take(entry::extra(e));

            std::uint32_t d = dist[bits.peek(kDistTableBits)];
            if (d & entry::kSubtable) [[unlikely]] {
                bits.drop(kDistTableBits);
                d = dist[entry::value(d) + bits.peek(entry::extra(d))];
            }
            bits.drop(entry::bits(d));
            const std::size_t distance = entry::value(d) + bits.take(entry::extra(d));
            if ((d & entry::kInvalid) || distance > pos) [[unlikely]] {
                ok = false;
                break;
            }
            copyMatch(out + pos, distance, length);
            pos += length;
        }
        bits_ = bits;
        pos_ = pos;
        return ok;
    }

    // Copies an LZ77 match; may write up to 15 bytes past dst + length (into the slack).
    static void copyMatch(std::uint8_t* dst, std::size_t distance, unsigned length) {
        const std::uint8_t* src = dst - distance;
        std::uint8_t* const end = dst + length;
        if (distance >= 16) {
            do {
                std::memcpy(dst, src, 16);
                dst += 16;
                src += 16;
            } while (dst < end);
        } else if (distance == 1) {
            std::memset(dst, *src, length);
        } else if (distance >= 8) {
            do {
                std::memcpy(dst, src, 8);
                dst += 8;
                src += 8;
            } while (dst < end);
        } else {
            while (dst < end) *dst++ = *src++;
        }
    }

    BitReader bits_;
    std::vector<std::uint8_t> out_;
    std::size_t pos_ = 0;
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
