//! Inflate: decompress a raw DEFLATE stream (RFC 1951).
use std::io::Write;
use std::sync::OnceLock;
use std::time::Instant;

// BEGIN ALGORITHM
/// Any malformed stream.
#[derive(Debug)]
struct Malformed;

type Result<T> = std::result::Result<T, Malformed>;

/// Reads bits least-significant first, as DEFLATE packs them.
struct BitReader<'a> {
    input: &'a [u8],
    pos: usize,
    bits: u64,
    count: u32,
}

impl<'a> BitReader<'a> {
    fn new(input: &'a [u8]) -> Self {
        BitReader { input, pos: 0, bits: 0, count: 0 }
    }

    fn refill(&mut self) {
        while self.count <= 56 && self.pos < self.input.len() {
            self.bits |= (self.input[self.pos] as u64) << self.count;
            self.pos += 1;
            self.count += 8;
        }
    }

    fn peek(&mut self, n: u32) -> u32 {
        if self.count < n {
            self.refill();
        }
        (self.bits & ((1u64 << n) - 1)) as u32
    }

    fn consume(&mut self, n: u32) -> Result<()> {
        if n > self.count {
            return Err(Malformed); // the stream ended inside a code
        }
        self.bits >>= n;
        self.count -= n;
        Ok(())
    }

    fn take(&mut self, n: u32) -> Result<u32> {
        let value = self.peek(n);
        self.consume(n)?;
        Ok(value)
    }

    /// Drops the bits up to the next byte boundary and returns the reader to whole bytes.
    fn align_to_byte(&mut self) -> Result<()> {
        self.consume(self.count % 8)?;
        self.pos -= (self.count / 8) as usize;
        self.bits = 0;
        self.count = 0;
        Ok(())
    }

    fn bytes(&mut self, n: usize) -> Result<&'a [u8]> {
        let slice = self.input.get(self.pos..self.pos + n).ok_or(Malformed)?;
        self.pos += n;
        Ok(slice)
    }
}

/// A canonical Huffman code as a lookup table indexed by the next `bits` input bits.
/// Each entry is symbol << 4 | code length; 0 marks a bit pattern that is no code.
struct Huffman {
    bits: u32,
    table: Vec<u16>,
}

impl Huffman {
    fn new(lengths: &[u8]) -> Result<Self> {
        let mut count = [0i32; 16];
        for &len in lengths {
            count[len as usize] += 1;
        }
        count[0] = 0;
        let (mut left, mut bits) = (1i32, 0u32);
        for len in 1..16 {
            left = left * 2 - count[len];
            if left < 0 {
                return Err(Malformed); // over-subscribed (RFC 1951 3.2.2)
            }
            if count[len] > 0 {
                bits = len as u32;
            }
        }
        let mut next = [0u32; 16];
        let mut code = 0u32;
        for len in 1..16 {
            code = (code + count[len - 1] as u32) << 1;
            next[len] = code;
        }
        let mut table = vec![0u16; 1 << bits];
        for (sym, &len) in lengths.iter().enumerate().filter(|(_, len)| **len > 0) {
            let len = len as usize;
            let reversed = next[len].reverse_bits() >> (32 - len);
            next[len] += 1;
            for i in (reversed as usize..table.len()).step_by(1 << len) {
                table[i] = (sym << 4 | len) as u16;
            }
        }
        Ok(Huffman { bits, table })
    }

    fn decode(&self, input: &mut BitReader) -> Result<usize> {
        let entry = self.table[input.peek(self.bits) as usize];
        if entry == 0 {
            return Err(Malformed);
        }
        input.consume((entry & 15) as u32)?;
        Ok((entry >> 4) as usize)
    }
}

const LENGTH_BASE: [u16; 29] = [
    3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258,
];
const LENGTH_EXTRA: [u8; 29] = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
const DIST_BASE: [u16; 30] = [
    1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145,
    8193, 12289, 16385, 24577,
];
const DIST_EXTRA: [u8; 30] = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13];

fn inflate_block(input: &mut BitReader, out: &mut Vec<u8>, lit: &Huffman, dist: &Huffman) -> Result<()> {
    loop {
        match lit.decode(input)? {
            sym @ 0..=255 => out.push(sym as u8),
            256 => return Ok(()),
            sym @ 257..=285 => {
                let i = sym - 257;
                let len = LENGTH_BASE[i] as usize + input.take(LENGTH_EXTRA[i] as u32)? as usize;
                let dsym = dist.decode(input)?;
                if dsym > 29 {
                    return Err(Malformed);
                }
                let d = DIST_BASE[dsym] as usize + input.take(DIST_EXTRA[dsym] as u32)? as usize;
                if d > out.len() {
                    return Err(Malformed);
                }
                let from = out.len() - d;
                for i in from..from + len {
                    out.push(out[i]); // may overlap what it writes
                }
            }
            _ => return Err(Malformed),
        }
    }
}

fn dynamic_codes(input: &mut BitReader) -> Result<(Huffman, Huffman)> {
    const ORDER: [usize; 19] = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];
    let nlit = input.take(5)? as usize + 257;
    let ndist = input.take(5)? as usize + 1;
    let nclen = input.take(4)? as usize + 4;
    let mut clen = [0u8; 19];
    for &i in &ORDER[..nclen] {
        clen[i] = input.take(3)? as u8;
    }
    let clcode = Huffman::new(&clen)?;
    let mut lengths = Vec::with_capacity(nlit + ndist);
    while lengths.len() < nlit + ndist {
        let (value, repeat) = match clcode.decode(input)? {
            sym @ 0..=15 => (sym as u8, 1),
            16 => (*lengths.last().ok_or(Malformed)?, 3 + input.take(2)? as usize),
            17 => (0, 3 + input.take(3)? as usize),
            _ => (0, 11 + input.take(7)? as usize),
        };
        if lengths.len() + repeat > nlit + ndist {
            return Err(Malformed);
        }
        lengths.extend(std::iter::repeat_n(value, repeat));
    }
    Ok((Huffman::new(&lengths[..nlit])?, Huffman::new(&lengths[nlit..])?))
}

fn fixed_codes() -> &'static (Huffman, Huffman) {
    static CODES: OnceLock<(Huffman, Huffman)> = OnceLock::new();
    CODES.get_or_init(|| {
        let lit: Vec<u8> = (0..288).map(|i| match i { 0..144 => 8, 144..256 => 9, 256..280 => 7, _ => 8 }).collect();
        (Huffman::new(&lit).unwrap(), Huffman::new(&[5; 30]).unwrap())
    })
}

/// The decompressed bytes, or None if the stream is malformed.
fn inflate(stream: &[u8]) -> Option<Vec<u8>> {
    let mut input = BitReader::new(stream);
    let mut out = Vec::new();
    let mut run = || -> Result<()> {
        loop {
            let last = input.take(1)? == 1;
            match input.take(2)? {
                0 => {
                    input.align_to_byte()?;
                    let header = input.bytes(4)?;
                    let len = u16::from_le_bytes([header[0], header[1]]);
                    let nlen = u16::from_le_bytes([header[2], header[3]]);
                    if len != !nlen {
                        return Err(Malformed);
                    }
                    out.extend_from_slice(input.bytes(len as usize)?);
                }
                1 => {
                    let (lit, dist) = fixed_codes();
                    inflate_block(&mut input, &mut out, lit, dist)?;
                }
                2 => {
                    let (lit, dist) = dynamic_codes(&mut input)?;
                    inflate_block(&mut input, &mut out, &lit, &dist)?;
                }
                _ => return Err(Malformed),
            }
            if last {
                return Ok(());
            }
        }
    };
    run().ok()?;
    Some(out)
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
