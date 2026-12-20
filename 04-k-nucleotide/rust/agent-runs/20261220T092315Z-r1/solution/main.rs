//! k-nucleotide: count the k-mers of a DNA string with a hash map.
use std::collections::HashMap;
use std::time::Instant;

// BEGIN ALGORITHM
use std::hash::{BuildHasherDefault, Hasher};

const PROBES: [&str; 5] = ["GGT", "GGTA", "GGTATT", "GGTATTTTAATT", "GGTATTTTAATTTATAGT"];

/// Largest k whose 2-bit packed encoding fits in a `u64` key.
const MAX_K: usize = 32;

/// 2-bit code of each base. Only A, C, G and T occur in valid input; the order A < C < G < T is
/// kept so that packed keys compare like the k-mers they encode.
const CODE: [u8; 256] = {
    let mut table = [0u8; 256];
    table[b'A' as usize] = 0;
    table[b'C' as usize] = 1;
    table[b'G' as usize] = 2;
    table[b'T' as usize] = 3;
    table
};

/// Hasher for packed k-mer keys: one folded 64x64->128 multiply, which spreads the dense,
/// low-entropy keys over both the high bits (control bytes) and low bits (bucket index).
#[derive(Default)]
struct KmerHasher(u64);

impl Hasher for KmerHasher {
    #[inline]
    fn write(&mut self, bytes: &[u8]) {
        // Not used for u64 keys; kept correct for any other input.
        for &b in bytes {
            self.write_u64(u64::from(b));
        }
    }

    #[inline]
    fn write_u64(&mut self, n: u64) {
        let m = u128::from(self.0 ^ n) * 0x9E37_79B9_7F4A_7C15_u128;
        self.0 = (m as u64) ^ ((m >> 64) as u64);
    }

    #[inline]
    fn finish(&self) -> u64 {
        self.0
    }
}

type KmerMap<V> = HashMap<u64, V, BuildHasherDefault<KmerHasher>>;

/// Bit mask covering the 2k bits of a packed k-mer.
fn key_mask(k: usize) -> u64 {
    assert!((1..=MAX_K).contains(&k), "k must be in 1..={MAX_K}, got {k}");
    if k == MAX_K { u64::MAX } else { (1u64 << (2 * k)) - 1 }
}

/// Packs a whole k-mer into its key.
fn pack(kmer: &[u8]) -> u64 {
    kmer.iter().fold(0, |key, &b| (key << 2) | u64::from(CODE[usize::from(b)]))
}

/// Calls `f(key, start)` for every k-mer of dna, in order, using a rolling 2-bit encoding.
#[inline]
fn for_each_kmer(dna: &[u8], k: usize, mut f: impl FnMut(u64, usize)) {
    let mask = key_mask(k);
    if dna.len() < k {
        return;
    }
    let (head, tail) = dna.split_at(k - 1);
    let mut key = pack(head);
    for (start, &b) in tail.iter().enumerate() {
        key = ((key << 2) | u64::from(CODE[usize::from(b)])) & mask;
        f(key, start);
    }
}

/// Initial capacity for a map of k-mers: no more than there are windows or possible keys, and
/// bounded so that a long input with few distinct k-mers does not reserve memory it never uses.
fn capacity(len: usize, k: usize) -> usize {
    const MAX_RESERVE: usize = 1 << 20;
    let windows = (len + 1).saturating_sub(k);
    let keys = u32::try_from(2 * k)
        .ok()
        .and_then(|bits| 1usize.checked_shl(bits))
        .unwrap_or(usize::MAX);
    windows.min(keys).min(MAX_RESERVE)
}

/// All k-mers of dna with their counts, most frequent first, then alphabetically. Use a hash map.
fn frequencies(dna: &[u8], k: usize) -> Vec<(&[u8], u32)> {
    // Per key: (count, start of its first occurrence), so the k-mer can be borrowed from dna.
    let mut counts: KmerMap<(u32, usize)> =
        HashMap::with_capacity_and_hasher(capacity(dna.len(), k), Default::default());
    for_each_kmer(dna, k, |key, start| counts.entry(key).or_insert((0, start)).0 += 1);

    // Packed keys order like the k-mers themselves, so sort on the integers.
    let mut by_key: Vec<(u64, u32, usize)> =
        counts.into_iter().map(|(key, (n, start))| (key, n, start)).collect();
    by_key.sort_unstable_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(&b.0)));
    by_key.into_iter().map(|(_, n, start)| (&dna[start..start + k], n)).collect()
}

/// How many times probe occurs in dna (overlaps count): count all k-mers of its length in a hash map.
fn occurrences(dna: &[u8], probe: &str) -> u32 {
    let k = probe.len();
    let mut counts: KmerMap<u32> =
        HashMap::with_capacity_and_hasher(capacity(dna.len(), k), Default::default());
    for_each_kmer(dna, k, |key, _| *counts.entry(key).or_insert(0) += 1);
    counts.get(&pack(probe.as_bytes())).copied().unwrap_or(0)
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
