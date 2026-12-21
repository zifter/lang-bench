//! Inflate: decompress a raw DEFLATE stream (RFC 1951).
use std::io::Write;
use std::time::Instant;

// BEGIN ALGORITHM
//
// Design notes
// ------------
// * Bits are read LSB-first through a 64-bit buffer. Every refill tops the buffer up to at
//   least 56 bits, which covers the longest symbol sequence decoded between refills
//   (15 + 5 bits for a length, 15 + 13 bits for a distance = 48 bits).
// * Past the end of the input the reader feeds zero bytes, and refuses (returns None) as soon
//   as any of those padding bits would have been consumed: that is how truncated streams are
//   detected without a bounds check on every bit read.
// * Huffman codes are decoded with a two-level table (zlib/libdeflate style): a primary table
//   indexed by the next `primary` bits, with subtables for longer codes.
// * The output buffer always keeps `SLACK` spare bytes past the write position so that match
//   copies may be done in fixed-size chunks that overshoot the match end.

/// Table entry layout (u32):
///   bits  0..8   number of bits to consume (for a subtable pointer: the primary bits)
///   bits  8..12  number of extra bits (length/distance) or subtable index bits
///   bits 12..16  flags
///   bits 16..32  value: literal byte, length/distance base, code-length symbol, or subtable start
const F_LITERAL: u32 = 0x8000;
const F_END: u32 = 0x4000;
const F_SUBTABLE: u32 = 0x2000;
const F_INVALID: u32 = 0x1000;

const LITLEN_PRIMARY: u32 = 10;
const DIST_PRIMARY: u32 = 8;
const CODELEN_PRIMARY: u32 = 7;

/// Longest match (258) plus room for the overshoot of chunked copies.
const SLACK: usize = 258 + 32;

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
const CODELEN_ORDER: [usize; 19] = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];

/// Entry templates (everything except the bit count) for each literal/length symbol.
const LITLEN_TEMPLATES: [u32; 288] = {
    let mut t = [F_INVALID; 288];
    let mut s = 0;
    while s < 256 {
        t[s] = ((s as u32) << 16) | F_LITERAL;
        s += 1;
    }
    t[256] = F_END;
    let mut i = 0;
    while i < 29 {
        t[257 + i] = ((LENGTH_BASE[i] as u32) << 16) | ((LENGTH_EXTRA[i] as u32) << 8);
        i += 1;
    }
    t
};

/// Entry templates for each distance symbol; 30 and 31 are invalid.
const DIST_TEMPLATES: [u32; 32] = {
    let mut t = [F_INVALID; 32];
    let mut i = 0;
    while i < 30 {
        t[i] = ((DIST_BASE[i] as u32) << 16) | ((DIST_EXTRA[i] as u32) << 8);
        i += 1;
    }
    t
};

/// Entry templates for the code-length alphabet: the value is the symbol itself.
const CODELEN_TEMPLATES: [u32; 19] = {
    let mut t = [0; 19];
    let mut i = 0;
    while i < 19 {
        t[i] = (i as u32) << 16;
        i += 1;
    }
    t
};

#[inline(always)]
fn entry_bits(e: u32) -> u32 {
    e & 0xFF
}

#[inline(always)]
fn entry_extra(e: u32) -> u32 {
    (e >> 8) & 0xF
}

#[inline(always)]
fn entry_value(e: u32) -> usize {
    (e >> 16) as usize
}

/// A two-level canonical Huffman decoding table.
struct Table {
    entries: Vec<u32>,
    primary: u32,
}

impl Table {
    fn new(primary: u32) -> Self {
        Table { entries: Vec::with_capacity(2048), primary }
    }

    /// Builds the table from per-symbol code lengths. Fails if the code is over-subscribed.
    /// Incomplete codes are accepted; their unused bit patterns decode as invalid.
    fn build(&mut self, lengths: &[u8], templates: &[u32]) -> Option<()> {
        let primary = self.primary;
        let psize = 1usize << primary;

        let mut count = [0u16; 16];
        for &l in lengths {
            count[l as usize] += 1;
        }
        count[0] = 0;
        let mut left: i32 = 1;
        for &c in &count[1..] {
            left = (left << 1) - c as i32;
            if left < 0 {
                return None;
            }
        }

        let mut next_code = [0u16; 16];
        let mut code = 0u16;
        for len in 1..16 {
            code = (code + count[len - 1]) << 1;
            next_code[len] = code;
        }

        // Bit-reversed canonical code of each symbol (DEFLATE sends codes MSB-first).
        let mut codes = [0u16; 288];
        let mut max_len = 0u32;
        for (sym, &l) in lengths.iter().enumerate() {
            if l != 0 {
                let c = next_code[l as usize];
                next_code[l as usize] += 1;
                codes[sym] = c.reverse_bits() >> (16 - l as u32);
                max_len = max_len.max(l as u32);
            }
        }

        let entries = &mut self.entries;
        entries.clear();
        entries.resize(psize, F_INVALID);

        // Allocate one subtable per primary prefix shared by codes longer than `primary`,
        // sized for the longest such code.
        if max_len > primary {
            let mut prefix_len = [0u8; 1 << LITLEN_PRIMARY];
            for (sym, &l) in lengths.iter().enumerate() {
                if l as u32 > primary {
                    let p = codes[sym] as usize & (psize - 1);
                    prefix_len[p] = prefix_len[p].max(l);
                }
            }
            for (p, &l) in prefix_len[..psize].iter().enumerate() {
                if l != 0 {
                    let sub_bits = l as u32 - primary;
                    let start = entries.len();
                    entries.resize(start + (1 << sub_bits), F_INVALID);
                    entries[p] = ((start as u32) << 16) | F_SUBTABLE | (sub_bits << 8) | primary;
                }
            }
        }

        for (sym, &l) in lengths.iter().enumerate() {
            let l = l as u32;
            if l == 0 {
                continue;
            }
            let rev = codes[sym] as usize;
            if l <= primary {
                let e = templates[sym] | l;
                for slot in entries[..psize].iter_mut().skip(rev).step_by(1 << l) {
                    *slot = e;
                }
            } else {
                let ptr = entries[rev & (psize - 1)];
                let start = entry_value(ptr);
                let size = 1usize << entry_extra(ptr);
                let sub_len = l - primary;
                let e = templates[sym] | sub_len;
                for slot in entries[start..start + size]
                    .iter_mut()
                    .skip(rev >> primary)
                    .step_by(1 << sub_len)
                {
                    *slot = e;
                }
            }
        }
        Some(())
    }
}

/// LSB-first bit reader over a byte slice.
struct BitReader<'a> {
    data: &'a [u8],
    /// Next byte to load into `buf`; may run past `data.len()` while zero padding is fed in.
    pos: usize,
    buf: u64,
    /// Number of valid bits in `buf` (bits above it may hold stale copies of upcoming input).
    count: u32,
}

impl<'a> BitReader<'a> {
    fn new(data: &'a [u8]) -> Self {
        BitReader { data, pos: 0, buf: 0, count: 0 }
    }

    /// Ensures at least 56 bits are buffered. Fails if padding bits past the end of the input
    /// have already been consumed, i.e. the stream is truncated.
    #[inline(always)]
    fn refill(&mut self) -> Option<()> {
        if let Some(chunk) = self.data.get(self.pos..self.pos + 8) {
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
        while self.count < 56 {
            let byte = self.data.get(self.pos).copied().unwrap_or(0);
            self.buf |= (byte as u64) << self.count;
            self.pos += 1;
            self.count += 8;
        }
        self.check_not_overrun()
    }

    /// Fails if any bit beyond the real input has been consumed.
    #[inline]
    fn check_not_overrun(&self) -> Option<()> {
        let padding_bits = self.pos.saturating_sub(self.data.len()) * 8;
        (padding_bits <= self.count as usize).then_some(())
    }

    #[inline(always)]
    fn peek(&self) -> u64 {
        self.buf
    }

    /// Drops `n` bits; the caller guarantees `n <= count`.
    #[inline(always)]
    fn consume(&mut self, n: u32) {
        self.buf >>= n;
        self.count -= n;
    }

    /// Reads `n <= 32` bits; the caller guarantees they are buffered.
    #[inline(always)]
    fn bits(&mut self, n: u32) -> u32 {
        let v = (self.buf & ((1u64 << n) - 1)) as u32;
        self.consume(n);
        v
    }

    /// Discards bits up to the next byte boundary and returns the byte offset reached,
    /// emptying the bit buffer. Fails if that offset lies past the end of the input.
    fn align_to_byte(&mut self) -> Option<usize> {
        let consumed_bits = self.pos * 8 - self.count as usize;
        let offset = consumed_bits.div_ceil(8);
        self.buf = 0;
        self.count = 0;
        self.pos = offset;
        (offset <= self.data.len()).then_some(offset)
    }
}

/// Decodes one symbol with `table`. Requires enough buffered bits (refill beforehand).
#[inline(always)]
fn decode(br: &mut BitReader, table: &Table) -> u32 {
    let bits = br.peek();
    let mut e = table.entries[(bits & ((1 << table.primary) - 1)) as usize];
    if e & F_SUBTABLE != 0 {
        br.consume(table.primary);
        let idx = entry_value(e) + (br.peek() & ((1 << entry_extra(e)) - 1)) as usize;
        e = table.entries[idx];
    }
    br.consume(entry_bits(e));
    e
}

/// Output buffer that keeps `SLACK` writable bytes past `len` at all times.
struct Output {
    buf: Vec<u8>,
    len: usize,
}

impl Output {
    fn new(capacity_hint: usize) -> Self {
        Output { buf: vec![0; capacity_hint.max(1 << 16) + SLACK], len: 0 }
    }

    /// Ensures `additional` bytes plus the slack fit after `len`.
    #[inline(always)]
    fn reserve(&mut self, additional: usize) {
        if self.len + additional + SLACK > self.buf.len() {
            self.grow(additional);
        }
    }

    #[cold]
    #[inline(never)]
    fn grow(&mut self, additional: usize) {
        let needed = self.len + additional + SLACK;
        let new_len = needed.max(self.buf.len() * 2);
        self.buf.resize(new_len, 0);
    }

    /// Appends a back-reference of `length <= 258` bytes at distance `dist` (already validated
    /// to be in `1..=len`). Needs the slack: chunked copies may write past the match end.
    #[inline(always)]
    fn copy_match(&mut self, dist: usize, length: usize) {
        let buf = &mut self.buf[..];
        let dst = self.len;
        let src = dst - dist;
        let end = dst + length;
        if dist >= 16 {
            let (mut s, mut d) = (src, dst);
            while d < end {
                buf.copy_within(s..s + 16, d);
                s += 16;
                d += 16;
            }
        } else if dist >= 8 {
            let (mut s, mut d) = (src, dst);
            while d < end {
                buf.copy_within(s..s + 8, d);
                s += 8;
                d += 8;
            }
        } else if dist == 1 {
            let byte = buf[src];
            buf[dst..dst + length].fill(byte);
        } else {
            for i in dst..end {
                buf[i] = buf[i - dist];
            }
        }
        self.len = end;
    }

    fn finish(mut self) -> Vec<u8> {
        self.buf.truncate(self.len);
        self.buf
    }
}

fn read_stored_block(br: &mut BitReader, out: &mut Output) -> Option<()> {
    let offset = br.align_to_byte()?;
    let header = br.data.get(offset..offset + 4)?;
    let len = u16::from_le_bytes([header[0], header[1]]);
    let nlen = u16::from_le_bytes([header[2], header[3]]);
    if len != !nlen {
        return None;
    }
    let start = offset + 4;
    let bytes = br.data.get(start..start + len as usize)?;
    out.reserve(bytes.len());
    out.buf[out.len..out.len + bytes.len()].copy_from_slice(bytes);
    out.len += bytes.len();
    br.pos = start + bytes.len();
    Some(())
}

/// Reads the code-length header of a dynamic block and builds both decoding tables.
fn read_dynamic_tables(br: &mut BitReader, litlen: &mut Table, dist: &mut Table) -> Option<()> {
    br.refill()?;
    let hlit = br.bits(5) as usize + 257;
    let hdist = br.bits(5) as usize + 1;
    let hclen = br.bits(4) as usize + 4;

    let mut cl_lengths = [0u8; 19];
    for &sym in &CODELEN_ORDER[..hclen] {
        br.refill()?;
        cl_lengths[sym] = br.bits(3) as u8;
    }
    let mut cl_table = Table::new(CODELEN_PRIMARY);
    cl_table.build(&cl_lengths, &CODELEN_TEMPLATES)?;

    let total = hlit + hdist;
    let mut lengths = [0u8; 288 + 32];
    let mut i = 0;
    while i < total {
        br.refill()?;
        let e = decode(br, &cl_table);
        if e & F_INVALID != 0 {
            return None;
        }
        let sym = entry_value(e) as u8;
        let (value, repeat) = match sym {
            0..=15 => (sym, 1),
            16 => (*lengths[..i].last()?, 3 + br.bits(2) as usize),
            17 => (0, 3 + br.bits(3) as usize),
            _ => (0, 11 + br.bits(7) as usize),
        };
        if i + repeat > total {
            return None;
        }
        lengths[i..i + repeat].fill(value);
        i += repeat;
    }

    litlen.build(&lengths[..hlit], &LITLEN_TEMPLATES)?;
    dist.build(&lengths[hlit..total], &DIST_TEMPLATES)
}

/// Decodes the Huffman-coded data of one block, up to and including its end-of-block code.
fn read_huffman_block(
    br: &mut BitReader,
    out: &mut Output,
    litlen: &Table,
    dist: &Table,
) -> Option<()> {
    loop {
        br.refill()?;
        out.reserve(0);
        let mut e = decode(br, litlen);
        if e & F_LITERAL != 0 {
            out.buf[out.len] = entry_value(e) as u8;
            out.len += 1;
            // At least 41 bits remain: room for a second literal (15 bits) and, if the
            // second symbol is a length, its 5 extra bits but not a distance; so only take
            // the shortcut for literals.
            e = decode(br, litlen);
            if e & F_LITERAL != 0 {
                out.buf[out.len] = entry_value(e) as u8;
                out.len += 1;
                continue;
            }
            if e & (F_END | F_INVALID) == 0 {
                // A length symbol: make sure its extra bits and the distance code fit.
                br.refill()?;
            }
        }
        if e & (F_END | F_INVALID) != 0 {
            return (e & F_END != 0).then_some(());
        }

        let length = entry_value(e) + br.bits(entry_extra(e)) as usize;
        let d = decode(br, dist);
        if d & F_INVALID != 0 {
            return None;
        }
        let distance = entry_value(d) + br.bits(entry_extra(d)) as usize;
        if distance > out.len {
            return None;
        }
        out.copy_match(distance, length);
    }
}

/// The decompressed bytes, or None if the stream is malformed.
fn inflate(stream: &[u8]) -> Option<Vec<u8>> {
    let mut br = BitReader::new(stream);
    let mut out = Output::new(stream.len().saturating_mul(4));
    let mut litlen = Table::new(LITLEN_PRIMARY);
    let mut dist = Table::new(DIST_PRIMARY);

    loop {
        br.refill()?;
        let is_final = br.bits(1) == 1;
        match br.bits(2) {
            0 => read_stored_block(&mut br, &mut out)?,
            1 => {
                let mut lengths = [0u8; 288 + 32];
                lengths[..144].fill(8);
                lengths[144..256].fill(9);
                lengths[256..280].fill(7);
                lengths[280..288].fill(8);
                lengths[288..].fill(5);
                litlen.build(&lengths[..288], &LITLEN_TEMPLATES)?;
                dist.build(&lengths[288..], &DIST_TEMPLATES)?;
                read_huffman_block(&mut br, &mut out, &litlen, &dist)?;
            }
            2 => {
                read_dynamic_tables(&mut br, &mut litlen, &mut dist)?;
                read_huffman_block(&mut br, &mut out, &litlen, &dist)?;
            }
            _ => return None,
        }
        if is_final {
            break;
        }
    }
    br.check_not_overrun()?;
    Some(out.finish())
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
