//! Inflate: decompress a raw DEFLATE stream (RFC 1951).
use std::io::Write;
use std::time::Instant;

// BEGIN ALGORITHM
//
// Design notes:
// - Bits are read LSB-first from a 64-bit buffer that is refilled to >= 56 bits at a time, which is
//   enough for one complete length/distance pair (15 + 5 + 15 + 13 = 48 bits) without re-checking.
// - Past the end of the input the reader supplies zero bytes, but it fails as soon as any of them
//   would actually have been consumed, so truncated streams are reported instead of looping.
// - Huffman codes are decoded with a two-level lookup table (zlib style). Each entry already holds
//   the final meaning of the symbol (literal byte, length/distance base and extra-bit count, end of
//   block, subtable link, or invalid), so the hot loop needs one or two table loads per symbol.

/// Maximum code length in DEFLATE.
const MAX_BITS: usize = 15;
/// Primary table index widths.
const LITLEN_ROOT: u32 = 10;
const DIST_ROOT: u32 = 8;
const CODELEN_ROOT: u32 = 7;

/// Table entry layout (u32):
///   bits 0..4   number of bits to consume for this entry
///   bits 4..8   extra bits to read after the code (or subtable index width for `KIND_SUB`)
///   bits 8..11  kind
///   bits 16..32 value: literal byte, length/distance base, code-length symbol, or subtable offset
const KIND_LITERAL: u32 = 0;
const KIND_BASE: u32 = 1;
const KIND_END: u32 = 2;
const KIND_SUB: u32 = 3;
const KIND_INVALID: u32 = 4;

const INVALID_ENTRY: u32 = KIND_INVALID << 8;

#[inline(always)]
const fn entry(kind: u32, extra: u32, value: u32) -> u32 {
    (value << 16) | (kind << 8) | (extra << 4)
}
#[inline(always)]
const fn entry_len(e: u32) -> u32 {
    e & 0xF
}
#[inline(always)]
const fn entry_extra(e: u32) -> u32 {
    (e >> 4) & 0xF
}
#[inline(always)]
const fn entry_kind(e: u32) -> u32 {
    (e >> 8) & 0x7
}
#[inline(always)]
const fn entry_value(e: u32) -> u32 {
    e >> 16
}

const LENGTH_BASE: [u16; 29] = [
    3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131,
    163, 195, 227, 258,
];
const LENGTH_EXTRA: [u8; 29] = [
    0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0,
];
const DIST_BASE: [u16; 30] = [
    1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537,
    2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577,
];
const DIST_EXTRA: [u8; 30] = [
    0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13,
    13,
];
/// Order in which code-length code lengths are transmitted.
const CODELEN_ORDER: [usize; 19] = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];

fn litlen_entry(sym: usize) -> u32 {
    match sym {
        0..=255 => entry(KIND_LITERAL, 0, sym as u32),
        256 => entry(KIND_END, 0, 0),
        257..=285 => {
            let i = sym - 257;
            entry(KIND_BASE, u32::from(LENGTH_EXTRA[i]), u32::from(LENGTH_BASE[i]))
        }
        _ => INVALID_ENTRY,
    }
}

fn dist_entry(sym: usize) -> u32 {
    match sym {
        0..=29 => entry(KIND_BASE, u32::from(DIST_EXTRA[sym]), u32::from(DIST_BASE[sym])),
        _ => INVALID_ENTRY,
    }
}

fn codelen_entry(sym: usize) -> u32 {
    entry(KIND_LITERAL, 0, sym as u32)
}

/// Builds a two-level decoding table for the canonical Huffman code given by `lengths`.
/// Returns `None` if the code is over-subscribed. Incomplete codes are accepted; their unused
/// entries decode as invalid.
fn build_table(
    lengths: &[u8],
    root: u32,
    make_entry: fn(usize) -> u32,
    table: &mut Vec<u32>,
) -> Option<()> {
    let mut count = [0u16; MAX_BITS + 1];
    for &len in lengths {
        count[usize::from(len)] += 1;
    }
    count[0] = 0;

    let mut left: i32 = 1;
    for &c in &count[1..] {
        left = (left << 1) - i32::from(c);
        if left < 0 {
            return None;
        }
    }

    table.clear();
    table.resize(1 << root, INVALID_ENTRY);
    let Some(max_len) = (1..=MAX_BITS).rev().find(|&l| count[l] != 0) else {
        return Some(());
    };

    // Sort symbols by (length, symbol): canonical code order.
    let mut offsets = [0u16; MAX_BITS + 2];
    for l in 1..=MAX_BITS {
        offsets[l + 1] = offsets[l] + count[l];
    }
    let mut sorted = [0u16; 288];
    for (sym, &len) in lengths.iter().enumerate() {
        if len != 0 {
            let slot = &mut offsets[usize::from(len)];
            sorted[usize::from(*slot)] = sym as u16;
            *slot += 1;
        }
    }
    let total = usize::from(offsets[MAX_BITS]);

    let root_mask = (1usize << root) - 1;
    let mut remaining = count;
    let mut code: u32 = 0;
    let mut code_len: usize = 0;
    let mut sub_prefix = usize::MAX;
    let mut sub_offset = 0usize;
    let mut sub_bits = 0u32;

    for &sym in &sorted[..total] {
        let sym = usize::from(sym);
        let len = usize::from(lengths[sym]);
        code <<= len - code_len;
        code_len = len;
        let reversed = (code.reverse_bits() >> (32 - len)) as usize;
        code += 1;

        let value = make_entry(sym);
        if len as u32 <= root {
            let e = value | len as u32;
            let step = 1usize << len;
            let mut i = reversed;
            while i < table.len() {
                table[i] = e;
                i += step;
            }
        } else {
            let prefix = reversed & root_mask;
            if prefix != sub_prefix {
                // Size the subtable to fit all remaining codes sharing this prefix.
                let mut bits = len - root as usize;
                let mut room: i32 = 1 << bits;
                while bits + (root as usize) < max_len {
                    room -= i32::from(remaining[bits + root as usize]);
                    if room <= 0 {
                        break;
                    }
                    bits += 1;
                    room <<= 1;
                }
                sub_prefix = prefix;
                sub_bits = bits as u32;
                sub_offset = table.len();
                table.resize(sub_offset + (1 << bits), INVALID_ENTRY);
                table[prefix] = entry(KIND_SUB, sub_bits, sub_offset as u32) | root;
            }
            let sub_len = len - root as usize;
            let e = value | sub_len as u32;
            let step = 1usize << sub_len;
            let end = sub_offset + (1usize << sub_bits);
            let mut i = sub_offset + (reversed >> root);
            while i < end {
                table[i] = e;
                i += step;
            }
        }
        remaining[len] -= 1;
    }
    Some(())
}

/// LSB-first bit reader over the input stream.
struct BitReader<'a> {
    data: &'a [u8],
    /// Index of the next byte to load; may exceed `data.len()` by the number of zero bytes
    /// supplied past the end.
    pos: usize,
    buf: u64,
    /// Number of valid bits in `buf`. Bits above this may hold copies of upcoming input bits.
    count: u32,
}

impl<'a> BitReader<'a> {
    fn new(data: &'a [u8]) -> Self {
        BitReader { data, pos: 0, buf: 0, count: 0 }
    }

    /// Ensures at least 56 bits are buffered. Fails if bits past the end of the input have
    /// already been consumed.
    #[inline(always)]
    fn refill(&mut self) -> Option<()> {
        if let Some(bytes) = self.data.get(self.pos..self.pos + 8) {
            let word = u64::from_le_bytes(bytes.try_into().unwrap());
            self.buf |= word << self.count;
            self.pos += ((63 - self.count) >> 3) as usize;
            self.count |= 56;
            Some(())
        } else {
            self.refill_slow()
        }
    }

    #[cold]
    #[inline(never)]
    fn refill_slow(&mut self) -> Option<()> {
        self.check_overrun()?;
        while self.count < 56 {
            let byte = self.data.get(self.pos).copied().unwrap_or(0);
            self.buf |= u64::from(byte) << self.count;
            self.pos += 1;
            self.count += 8;
        }
        Some(())
    }

    /// Fails if any zero padding beyond the input has been consumed.
    fn check_overrun(&self) -> Option<()> {
        let padding_bits = self.pos.saturating_sub(self.data.len()) * 8;
        (padding_bits <= self.count as usize).then_some(())
    }

    #[inline(always)]
    fn peek(&self) -> u64 {
        self.buf
    }

    #[inline(always)]
    fn consume(&mut self, n: u32) {
        debug_assert!(n <= self.count);
        self.buf >>= n;
        self.count -= n;
    }

    /// Reads `n` (<= 32) bits; the caller must have refilled enough bits.
    #[inline(always)]
    fn bits(&mut self, n: u32) -> u32 {
        let v = (self.buf & ((1u64 << n) - 1)) as u32;
        self.consume(n);
        v
    }

    /// Discards bits up to the next byte boundary and returns the byte position of the reader,
    /// emptying the bit buffer. Fails if that position lies past the end of the input.
    fn align_to_byte(&mut self) -> Option<usize> {
        self.consume(self.count & 7);
        let pos = self.pos - (self.count / 8) as usize;
        self.buf = 0;
        self.count = 0;
        self.pos = pos;
        (pos <= self.data.len()).then_some(pos)
    }
}

/// Decodes one symbol entry (resolving subtables) and consumes its code bits.
#[inline(always)]
fn decode(reader: &mut BitReader, table: &[u32], root: u32) -> u32 {
    let bits = reader.peek();
    let mut e = table[(bits & ((1 << root) - 1)) as usize];
    if entry_kind(e) == KIND_SUB {
        let sub = (bits >> root) & ((1 << entry_extra(e)) - 1);
        reader.consume(root);
        e = table[entry_value(e) as usize + sub as usize];
    }
    reader.consume(entry_len(e));
    e
}

/// Output slack kept beyond the write position so matches can be copied in whole chunks.
const OUT_SLACK: usize = 258 + 32;

struct Output {
    buf: Vec<u8>,
    pos: usize,
}

impl Output {
    #[inline(always)]
    fn reserve(&mut self, n: usize) {
        if self.buf.len() - self.pos < n {
            self.grow(n);
        }
    }

    #[cold]
    #[inline(never)]
    fn grow(&mut self, n: usize) {
        let new_len = (self.buf.len() * 2).max(self.pos + n).max(1 << 16);
        self.buf.resize(new_len, 0);
    }

    /// Copies a match of `len` bytes from `dist` back. Requires `1 <= dist <= pos` and
    /// `OUT_SLACK` reserved bytes.
    #[inline(always)]
    fn copy_match(&mut self, dist: usize, len: usize) {
        let out = &mut self.buf[..];
        let dst = self.pos;
        let src = dst - dist;
        if dist >= 16 {
            // Chunked copy; each chunk reads only bytes already final. May overshoot by up to
            // 15 bytes, which lie within the reserved slack and will be overwritten later.
            let mut i = 0;
            while i < len {
                let chunk: [u8; 16] = out[src + i..src + i + 16].try_into().unwrap();
                out[dst + i..dst + i + 16].copy_from_slice(&chunk);
                i += 16;
            }
        } else if dist == 1 {
            let b = out[src];
            out[dst..dst + len].fill(b);
        } else if dist >= 8 {
            let mut i = 0;
            while i < len {
                let chunk: [u8; 8] = out[src + i..src + i + 8].try_into().unwrap();
                out[dst + i..dst + i + 8].copy_from_slice(&chunk);
                i += 8;
            }
        } else {
            // Short period: replicate by doubling the copied region.
            let mut done = 0;
            while done < len {
                let n = (len - done).min(dist + done);
                out.copy_within(src..src + n, dst + done);
                done += n;
            }
        }
        self.pos = dst + len;
    }
}

/// Decodes the compressed data of one Huffman block.
fn decode_block(
    reader: &mut BitReader,
    out: &mut Output,
    litlen: &[u32],
    dist: &[u32],
) -> Option<()> {
    loop {
        reader.refill()?;
        out.reserve(OUT_SLACK);
        let mut e = decode(reader, litlen, LITLEN_ROOT);
        if entry_kind(e) == KIND_LITERAL {
            out.buf[out.pos] = entry_value(e) as u8;
            out.pos += 1;
            // At least 56 - 15 bits remain: try a second literal without refilling.
            e = decode(reader, litlen, LITLEN_ROOT);
            if entry_kind(e) == KIND_LITERAL {
                out.buf[out.pos] = entry_value(e) as u8;
                out.pos += 1;
                continue;
            }
            // A length symbol may need up to 5 + 15 + 13 more bits.
            if reader.count < 33 {
                reader.refill()?;
            }
        }
        match entry_kind(e) {
            KIND_BASE => {
                let len = entry_value(e) as usize + reader.bits(entry_extra(e)) as usize;
                let d = decode(reader, dist, DIST_ROOT);
                if entry_kind(d) != KIND_BASE {
                    return None;
                }
                let distance = entry_value(d) as usize + reader.bits(entry_extra(d)) as usize;
                if distance > out.pos {
                    return None;
                }
                out.copy_match(distance, len);
            }
            KIND_END => return Some(()),
            _ => return None,
        }
    }
}

/// Reads the code length definitions of a dynamic block and builds its decoding tables.
fn read_dynamic_tables(
    reader: &mut BitReader,
    litlen: &mut Vec<u32>,
    dist: &mut Vec<u32>,
) -> Option<()> {
    reader.refill()?;
    let hlit = reader.bits(5) as usize + 257;
    let hdist = reader.bits(5) as usize + 1;
    let hclen = reader.bits(4) as usize + 4;

    // Up to 19 * 3 = 57 bits: more than one refill guarantees, so refill halfway.
    let mut codelen_lengths = [0u8; 19];
    for (i, &sym) in CODELEN_ORDER[..hclen].iter().enumerate() {
        if i % 16 == 0 {
            reader.refill()?;
        }
        codelen_lengths[sym] = reader.bits(3) as u8;
    }
    let mut codelen_table = Vec::with_capacity(1 << CODELEN_ROOT);
    build_table(&codelen_lengths, CODELEN_ROOT, codelen_entry, &mut codelen_table)?;

    let total = hlit + hdist;
    let mut lengths = [0u8; 288 + 32];
    let mut i = 0;
    while i < total {
        reader.refill()?;
        let e = decode(reader, &codelen_table, CODELEN_ROOT);
        if entry_kind(e) != KIND_LITERAL {
            return None;
        }
        let sym = entry_value(e) as u8;
        let (value, repeat) = match sym {
            0..=15 => {
                lengths[i] = sym;
                i += 1;
                continue;
            }
            16 => {
                let prev = *lengths[..i].last()?;
                (prev, 3 + reader.bits(2) as usize)
            }
            17 => (0, 3 + reader.bits(3) as usize),
            _ => (0, 11 + reader.bits(7) as usize),
        };
        if i + repeat > total {
            return None;
        }
        lengths[i..i + repeat].fill(value);
        i += repeat;
    }

    build_table(&lengths[..hlit], LITLEN_ROOT, litlen_entry, litlen)?;
    build_table(&lengths[hlit..total], DIST_ROOT, dist_entry, dist)
}

fn fixed_tables(litlen: &mut Vec<u32>, dist: &mut Vec<u32>) {
    let mut lengths = [0u8; 288];
    lengths[..144].fill(8);
    lengths[144..256].fill(9);
    lengths[256..280].fill(7);
    lengths[280..].fill(8);
    build_table(&lengths, LITLEN_ROOT, litlen_entry, litlen).expect("fixed code is valid");
    build_table(&[5; 32], DIST_ROOT, dist_entry, dist).expect("fixed code is valid");
}

/// Copies a stored block's payload to the output.
fn stored_block(reader: &mut BitReader, out: &mut Output) -> Option<()> {
    let data = reader.data;
    let pos = reader.align_to_byte()?;
    let header = data.get(pos..pos + 4)?;
    let len = u16::from_le_bytes([header[0], header[1]]);
    let nlen = u16::from_le_bytes([header[2], header[3]]);
    if len != !nlen {
        return None;
    }
    let len = usize::from(len);
    let payload = data.get(pos + 4..pos + 4 + len)?;
    out.reserve(len + OUT_SLACK);
    out.buf[out.pos..out.pos + len].copy_from_slice(payload);
    out.pos += len;
    reader.pos = pos + 4 + len;
    Some(())
}

/// The decompressed bytes, or None if the stream is malformed.
fn inflate(stream: &[u8]) -> Option<Vec<u8>> {
    let mut reader = BitReader::new(stream);
    let mut out = Output { buf: Vec::new(), pos: 0 };
    out.grow(stream.len().saturating_mul(4));

    let mut litlen = Vec::with_capacity(2048);
    let mut dist = Vec::with_capacity(512);
    let mut fixed: Option<(Vec<u32>, Vec<u32>)> = None;

    loop {
        reader.refill()?;
        let is_final = reader.bits(1) == 1;
        match reader.bits(2) {
            0 => stored_block(&mut reader, &mut out)?,
            1 => {
                let (fl, fd) = fixed.get_or_insert_with(|| {
                    let (mut l, mut d) = (Vec::new(), Vec::new());
                    fixed_tables(&mut l, &mut d);
                    (l, d)
                });
                decode_block(&mut reader, &mut out, fl, fd)?;
            }
            2 => {
                read_dynamic_tables(&mut reader, &mut litlen, &mut dist)?;
                decode_block(&mut reader, &mut out, &litlen, &dist)?;
            }
            _ => return None,
        }
        if is_final {
            break;
        }
    }
    reader.check_overrun()?;

    out.buf.truncate(out.pos);
    Some(out.buf)
}
// END ALGORITHM

fn main() {
    let path = std::env::args().nth(1).expect("usage: main INPUT");
    let stream = std::fs::read(path).unwrap();

    let start = Instant::now();
    let out = inflate(&stream);
    let elapsed = start.elapsed();

    let mut stdout = std::io::stdout().lock();
    match out {
        Some(bytes) => stdout.write_all(&bytes).unwrap(),
        None => stdout.write_all(b"invalid input\n").unwrap(),
    }
    eprintln!("time_ns={}", elapsed.as_nanos());
}
