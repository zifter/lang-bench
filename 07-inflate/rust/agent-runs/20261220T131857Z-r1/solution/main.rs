//! Inflate: decompress a raw DEFLATE stream (RFC 1951).
use std::io::Write;
use std::time::Instant;

// BEGIN ALGORITHM
/// The decompressed bytes, or None if the stream is malformed.
fn inflate(stream: &[u8]) -> Option<Vec<u8>> {
    let mut inflater = Inflater {
        bits: BitReader::new(stream),
        out: Vec::with_capacity(stream.len().saturating_mul(4).max(1 << 12)),
        lit: Table::default(),
        dist: Table::default(),
    };
    inflater.run()?;
    Some(inflater.out)
}

/// Bits of the literal/length symbol resolved by the first lookup.
const LIT_ROOT: u32 = 10;
/// Bits of the distance symbol resolved by the first lookup.
const DIST_ROOT: u32 = 8;
/// Bits of the code-length symbol resolved by the first lookup (its max length).
const CLEN_ROOT: u32 = 7;
const MAX_BITS: usize = 15;

/// Order in which code-length code lengths are transmitted (RFC 1951 3.2.7).
const CLEN_ORDER: [usize; 19] = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];

const LEN_BASE: [u16; 29] = [
    3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115,
    131, 163, 195, 227, 258,
];
const LEN_EXTRA: [u8; 29] = [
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

/// A decoding-table entry packed into a `u32`:
/// bits 0..8 hold the number of code bits to consume, bits 8..16 hold flags plus
/// an extra-bit count (or subtable index width), and bits 16..32 hold the value
/// (literal byte, length/distance base, code-length symbol, or subtable offset).
#[derive(Clone, Copy)]
struct Entry(u32);

impl Entry {
    const LITERAL: u32 = 0x10;
    const END: u32 = 0x20;
    const SUBTABLE: u32 = 0x40;
    const INVALID: u32 = 0x80;
    const EXTRA_MASK: u32 = 0x0f;

    const fn new(code_len: u32, flags: u32, value: u32) -> Self {
        Entry(code_len | (flags << 8) | (value << 16))
    }

    #[inline(always)]
    fn code_len(self) -> u32 {
        self.0 & 0xff
    }

    #[inline(always)]
    fn flags(self) -> u32 {
        (self.0 >> 8) & 0xff
    }

    #[inline(always)]
    fn extra(self) -> u32 {
        self.flags() & Self::EXTRA_MASK
    }

    #[inline(always)]
    fn value(self) -> u32 {
        self.0 >> 16
    }
}

/// What a symbol of a given alphabet decodes to (code length excluded).
type SymbolInfo = fn(usize) -> (u32, u32);

fn lit_info(sym: usize) -> (u32, u32) {
    match sym {
        0..=255 => (Entry::LITERAL, sym as u32),
        256 => (Entry::END, 0),
        257..=285 => (LEN_EXTRA[sym - 257] as u32, LEN_BASE[sym - 257] as u32),
        _ => (Entry::INVALID, 0),
    }
}

fn dist_info(sym: usize) -> (u32, u32) {
    match sym {
        0..=29 => (DIST_EXTRA[sym] as u32, DIST_BASE[sym] as u32),
        _ => (Entry::INVALID, 0),
    }
}

fn clen_info(sym: usize) -> (u32, u32) {
    (0, sym as u32)
}

/// A two-level canonical Huffman decoding table (root table plus subtables).
#[derive(Default)]
struct Table {
    entries: Vec<Entry>,
    root: u32,
}

impl Table {
    /// Builds the table for `lengths`. Fails on an over-subscribed code;
    /// incomplete codes are accepted and their unused entries decode as invalid.
    fn build(&mut self, lengths: &[u8], root: u32, info: SymbolInfo) -> Option<()> {
        let mut count = [0u16; MAX_BITS + 1];
        for &len in lengths {
            count[len as usize] += 1;
        }
        count[0] = 0;

        let mut left: i32 = 1;
        for &c in &count[1..] {
            left = (left << 1) - c as i32;
            if left < 0 {
                return None;
            }
        }

        // Sort symbols by code length (stable, so by symbol within a length).
        let mut offsets = [0u16; MAX_BITS + 2];
        for len in 1..=MAX_BITS {
            offsets[len + 1] = offsets[len] + count[len];
        }
        let mut sorted = [0u16; 288];
        for (sym, &len) in lengths.iter().enumerate() {
            if len != 0 {
                sorted[offsets[len as usize] as usize] = sym as u16;
                offsets[len as usize] += 1;
            }
        }
        let used = offsets[MAX_BITS] as usize;
        let sorted = &sorted[..used];

        let root_size = 1usize << root;
        self.root = root;
        self.entries.clear();
        self.entries.resize(root_size, Entry::new(0, Entry::INVALID, 0));

        let mut code: u32 = 0; // canonical code, MSB-first
        let mut len: u32 = 0;
        let mut remaining = count;
        let mut sub_prefix = u32::MAX; // root index of the current subtable
        let mut sub_offset = 0usize;
        let mut sub_bits = 0u32;

        for (i, &sym) in sorted.iter().enumerate() {
            let sym_len = lengths[sym as usize] as u32;
            if i > 0 {
                code += 1;
            }
            if sym_len != len {
                code <<= sym_len - len;
                len = sym_len;
            }
            let rev = reverse_bits(code, len);
            let (flags, value) = info(sym as usize);

            if len <= root {
                let entry = Entry::new(len, flags, value);
                let mut idx = rev as usize;
                while idx < root_size {
                    self.entries[idx] = entry;
                    idx += 1 << len;
                }
            } else {
                let prefix = rev & (root_size as u32 - 1);
                if prefix != sub_prefix {
                    // Size the subtable to hold every remaining code sharing this prefix.
                    sub_bits = len - root;
                    let mut avail: i32 = 1 << sub_bits;
                    while sub_bits + root < MAX_BITS as u32 {
                        avail -= remaining[(sub_bits + root) as usize] as i32;
                        if avail <= 0 {
                            break;
                        }
                        sub_bits += 1;
                        avail <<= 1;
                    }
                    sub_offset = self.entries.len();
                    self.entries.resize(
                        sub_offset + (1 << sub_bits),
                        Entry::new(0, Entry::INVALID, 0),
                    );
                    self.entries[prefix as usize] =
                        Entry::new(root, Entry::SUBTABLE | sub_bits, sub_offset as u32);
                    sub_prefix = prefix;
                }
                let entry = Entry::new(len - root, flags, value);
                let mut idx = (rev >> root) as usize;
                while idx < 1 << sub_bits {
                    self.entries[sub_offset + idx] = entry;
                    idx += 1 << (len - root);
                }
            }
            remaining[len as usize] -= 1;
        }
        Some(())
    }

    /// Looks up the entry for the next code in `bits`, which must hold at
    /// least 15 valid bits. Consumes the root bits of a two-level code.
    #[inline(always)]
    fn lookup(&self, bits: &mut BitReader) -> Entry {
        let mask = (1u64 << self.root) - 1;
        let entry = self.entries[(bits.buf & mask) as usize];
        if entry.flags() & Entry::SUBTABLE == 0 {
            return entry;
        }
        bits.consume(entry.code_len());
        let sub_mask = (1u64 << entry.extra()) - 1;
        self.entries[entry.value() as usize + (bits.buf & sub_mask) as usize]
    }
}

fn reverse_bits(code: u32, len: u32) -> u32 {
    code.reverse_bits() >> (32 - len)
}

/// LSB-first bit reader. Reading past the end of the input yields zero bits;
/// a refill reports an error once any of those padding bits have been consumed.
struct BitReader<'a> {
    input: &'a [u8],
    /// Next input byte to load; may run past `input.len()` by padding bytes.
    pos: usize,
    buf: u64,
    count: u32,
}

impl<'a> BitReader<'a> {
    fn new(input: &'a [u8]) -> Self {
        BitReader { input, pos: 0, buf: 0, count: 0 }
    }

    /// Ensures at least 56 bits are buffered.
    #[inline(always)]
    fn refill(&mut self) -> Option<()> {
        if let Some(chunk) = self.input.get(self.pos..self.pos + 8) {
            let word = u64::from_le_bytes(chunk.try_into().unwrap());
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
        // Stop below 64 so the fast path's shift by `count` stays in range.
        while self.count < 56 {
            let byte = self.input.get(self.pos).copied().unwrap_or(0);
            self.buf |= (byte as u64) << self.count;
            self.pos += 1;
            self.count += 8;
        }
        self.check_overrun()
    }

    /// Fails if bits beyond the end of the input have been consumed.
    fn check_overrun(&self) -> Option<()> {
        let padding_bits = self.pos.saturating_sub(self.input.len()) * 8;
        (padding_bits <= self.count as usize).then_some(())
    }

    #[inline(always)]
    fn consume(&mut self, n: u32) {
        self.buf >>= n;
        self.count -= n;
    }

    /// Returns the next `n` (at most 32) bits without refilling.
    #[inline(always)]
    fn take(&mut self, n: u32) -> u32 {
        let value = (self.buf & ((1u64 << n) - 1)) as u32;
        self.consume(n);
        value
    }

    /// Refills, then reads `n` (at most 32) bits.
    fn read(&mut self, n: u32) -> Option<u32> {
        self.refill()?;
        Some(self.take(n))
    }

    /// Discards buffered bits up to the next byte boundary and returns the
    /// remaining input from that boundary, rewinding the buffer.
    fn align_to_byte(&mut self) -> Option<usize> {
        self.consume(self.count & 7);
        let byte_pos = self.pos - (self.count / 8) as usize;
        self.buf = 0;
        self.count = 0;
        self.pos = byte_pos;
        (byte_pos <= self.input.len()).then_some(byte_pos)
    }
}

struct Inflater<'a> {
    bits: BitReader<'a>,
    out: Vec<u8>,
    lit: Table,
    dist: Table,
}

impl Inflater<'_> {
    fn run(&mut self) -> Option<()> {
        loop {
            let header = self.bits.read(3)?;
            match header >> 1 {
                0 => self.stored_block()?,
                1 => {
                    self.fixed_tables()?;
                    self.compressed_block()?;
                }
                2 => {
                    self.dynamic_tables()?;
                    self.compressed_block()?;
                }
                _ => return None,
            }
            if header & 1 == 1 {
                return self.bits.check_overrun();
            }
        }
    }

    fn stored_block(&mut self) -> Option<()> {
        let start = self.bits.align_to_byte()?;
        let input = self.bits.input;
        let header = input.get(start..start + 4)?;
        let len = u16::from_le_bytes([header[0], header[1]]);
        let nlen = u16::from_le_bytes([header[2], header[3]]);
        if len != !nlen {
            return None;
        }
        let data_start = start + 4;
        let data_end = data_start + len as usize;
        self.out.extend_from_slice(input.get(data_start..data_end)?);
        self.bits.pos = data_end;
        Some(())
    }

    fn fixed_tables(&mut self) -> Option<()> {
        let mut lengths = [0u8; 288];
        lengths[..144].fill(8);
        lengths[144..256].fill(9);
        lengths[256..280].fill(7);
        lengths[280..].fill(8);
        self.lit.build(&lengths, LIT_ROOT, lit_info)?;
        self.dist.build(&[5; 30], DIST_ROOT, dist_info)
    }

    fn dynamic_tables(&mut self) -> Option<()> {
        let bits = &mut self.bits;
        let header = bits.read(14)?;
        let hlit = (header & 0x1f) as usize + 257;
        let hdist = ((header >> 5) & 0x1f) as usize + 1;
        let hclen = (header >> 10) as usize + 4;

        let mut clen_lengths = [0u8; 19];
        for &sym in &CLEN_ORDER[..hclen] {
            clen_lengths[sym] = bits.read(3)? as u8;
        }
        let mut clen_table = Table::default();
        clen_table.build(&clen_lengths, CLEN_ROOT, clen_info)?;

        let total = hlit + hdist;
        let mut lengths = [0u8; 288 + 32];
        let mut i = 0;
        while i < total {
            bits.refill()?;
            let entry = clen_table.lookup(bits);
            if entry.flags() & Entry::INVALID != 0 {
                return None;
            }
            bits.consume(entry.code_len());
            let sym = entry.value();
            let (value, repeat) = match sym {
                0..=15 => (sym as u8, 1),
                16 => {
                    let prev = *lengths[..i].last()?;
                    (prev, 3 + bits.take(2) as usize)
                }
                17 => (0, 3 + bits.take(3) as usize),
                _ => (0, 11 + bits.take(7) as usize),
            };
            if i + repeat > total {
                return None;
            }
            lengths[i..i + repeat].fill(value);
            i += repeat;
        }

        self.lit.build(&lengths[..hlit], LIT_ROOT, lit_info)?;
        self.dist.build(&lengths[hlit..total], DIST_ROOT, dist_info)
    }

    fn compressed_block(&mut self) -> Option<()> {
        let bits = &mut self.bits;
        let out = &mut self.out;
        let lit = &self.lit;
        let dist = &self.dist;
        loop {
            // One refill covers a full length/distance pair: at most
            // 15 + 5 + 15 + 13 = 48 bits.
            bits.refill()?;
            let entry = lit.lookup(bits);
            bits.consume(entry.code_len());
            let flags = entry.flags();
            if flags & Entry::LITERAL != 0 {
                out.push(entry.value() as u8);
                continue;
            }
            if flags & (Entry::END | Entry::INVALID) != 0 {
                return if flags & Entry::END != 0 { Some(()) } else { None };
            }
            let length = entry.value() as usize + bits.take(entry.extra()) as usize;

            let entry = dist.lookup(bits);
            bits.consume(entry.code_len());
            if entry.flags() & Entry::INVALID != 0 {
                return None;
            }
            let distance = entry.value() as usize + bits.take(entry.extra()) as usize;
            copy_match(out, distance, length)?;
        }
    }
}

/// Appends `length` bytes copied from `distance` bytes back in `out`.
#[inline(always)]
fn copy_match(out: &mut Vec<u8>, distance: usize, length: usize) -> Option<()> {
    let start = out.len().checked_sub(distance)?;
    if distance >= length {
        out.extend_from_within(start..start + length);
    } else if distance == 1 {
        let byte = out[start];
        out.resize(out.len() + length, byte);
    } else {
        // The source overlaps the destination: the output from `start` is
        // periodic, so copy ever-larger already-written chunks.
        let end = out.len() + length;
        while out.len() < end {
            let chunk = (out.len() - start).min(end - out.len());
            out.extend_from_within(start..start + chunk);
        }
    }
    Some(())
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
