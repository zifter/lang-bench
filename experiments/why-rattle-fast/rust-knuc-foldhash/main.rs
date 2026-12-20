//! k-nucleotide: count the k-mers of a DNA string with a hash map.
use std::collections::HashMap as StdHashMap;
use std::hash::{BuildHasherDefault, Hasher};
use std::time::Instant;

// The only change from 04-k-nucleotide/rust/solution: the map hashes with a port of the default hasher of
// Rattle's HashMap (FoldHasher in Rattle's library, third_party/wyhash/core/src/hash/fold.rt): a fixed seed and
// a 64x64->128-bit multiply whose halves are joined by xor, instead of Rust's SipHash-1-3 with random keys.
type HashMap<K, V> = StdHashMap<K, V, BuildHasherDefault<FoldHasher>>;

const SEED: u64 = 0x243f_6a88_85a3_08d3;
const MULTIPLIER: u64 = 0x9e37_79b9_7f4a_7c15;

struct FoldHasher {
    state: u64,
}

impl Default for FoldHasher {
    #[inline]
    fn default() -> Self {
        FoldHasher { state: SEED }
    }
}

#[inline]
fn folded_multiply(a: u64, b: u64) -> u64 {
    let full = (a as u128) * (b as u128);
    (full as u64) ^ ((full >> 64) as u64)
}

#[inline]
fn read_u32(b: &[u8], end: usize) -> u64 {
    u32::from_le_bytes(b[end - 4..end].try_into().unwrap()) as u64
}

#[inline]
fn read_u64(b: &[u8], end: usize) -> u64 {
    u64::from_le_bytes(b[end - 8..end].try_into().unwrap())
}

#[inline]
fn read_short(b: &[u8]) -> u64 {
    let len = b.len();
    if len >= 4 {
        read_u32(b, 4) | read_u32(b, len) << (8 * (len - 4))
    } else if len > 0 {
        b[0] as u64 | (b[len >> 1] as u64) << 8 | (b[len - 1] as u64) << 16
    } else {
        0
    }
}

impl FoldHasher {
    #[inline]
    fn mix(&mut self, word: u64, len: u64) {
        self.state = folded_multiply(self.state ^ word, MULTIPLIER ^ len << 1);
    }
}

impl Hasher for FoldHasher {
    #[inline]
    fn finish(&self) -> u64 {
        self.state
    }

    #[inline]
    fn write(&mut self, bytes: &[u8]) {
        let len = bytes.len();
        if len <= 8 {
            self.mix(read_short(bytes), len as u64);
            return;
        }
        let mut state = self.state.wrapping_add(len as u64);
        let mut at = 0;
        while len - at > 16 {
            at += 16;
            state = folded_multiply(read_u64(bytes, at - 8) ^ state, read_u64(bytes, at) ^ MULTIPLIER);
        }
        let first = if len < 16 { 8 } else { len - 8 };
        self.state = folded_multiply(read_u64(bytes, first) ^ state, read_u64(bytes, len) ^ MULTIPLIER);
    }

    #[inline]
    fn write_u64(&mut self, i: u64) {
        self.mix(i, 8);
    }

    #[inline]
    fn write_usize(&mut self, i: usize) {
        self.write_u64(i as u64);
    }
}

// BEGIN ALGORITHM
const PROBES: [&str; 5] = ["GGT", "GGTA", "GGTATT", "GGTATTTTAATT", "GGTATTTTAATTTATAGT"];

fn count(dna: &[u8], k: usize) -> HashMap<&[u8], u32> {
    let mut counts = HashMap::default();
    for kmer in dna.windows(k) {
        *counts.entry(kmer).or_default() += 1;
    }
    counts
}

/// k-mers sorted by count, most frequent first, then alphabetically.
fn frequencies(dna: &[u8], k: usize) -> Vec<(&[u8], u32)> {
    let mut sorted: Vec<_> = count(dna, k).into_iter().collect();
    sorted.sort_by(|(a, x), (b, y)| y.cmp(x).then(a.cmp(b)));
    sorted
}

fn occurrences(dna: &[u8], probe: &str) -> u32 {
    count(dna, probe.len()).get(probe.as_bytes()).copied().unwrap_or(0)
}
// END ALGORITHM

fn main() {
    let path = std::env::args().nth(1).expect("usage: main INPUT");
    let dna = std::fs::read(path).unwrap();

    let start = Instant::now();
    let blocks = [frequencies(&dna, 1), frequencies(&dna, 2)];
    let found = PROBES.map(|p| occurrences(&dna, p));
    let elapsed = start.elapsed();

    for (k, block) in (1..).zip(&blocks) {
        for (kmer, n) in block {
            let percent = 100.0 * *n as f64 / (dna.len() + 1 - k) as f64;
            println!("{} {percent:.3}", std::str::from_utf8(kmer).unwrap());
        }
        println!();
    }
    for (n, probe) in found.iter().zip(PROBES) {
        println!("{n}\t{probe}");
    }
    eprintln!("time_ns={}", elapsed.as_nanos());
}
