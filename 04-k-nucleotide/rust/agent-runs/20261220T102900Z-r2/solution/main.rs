//! k-nucleotide: count the k-mers of a DNA string with a hash map.
use std::collections::HashMap;
use std::time::Instant;

// BEGIN ALGORITHM
const PROBES: [&str; 5] = ["GGT", "GGTA", "GGTATT", "GGTATTTTAATT", "GGTATTTTAATTTATAGT"];

/// Longest k-mer that fits in a packed `u64` key (2 bits per base).
const MAX_K: usize = 32;

/// 2-bit code of a base: A=0, C=1, T=2, G=3. The order is irrelevant because
/// sorting is done on the k-mer bytes themselves.
#[inline(always)]
fn code(base: u8) -> u64 {
    u64::from((base >> 1) & 3)
}

/// Packs a k-mer (k <= MAX_K) into a key.
fn pack(kmer: &[u8]) -> u64 {
    kmer.iter().fold(0, |acc, &b| (acc << 2) | code(b))
}

/// Hasher for packed k-mer keys: one 64x64->128 multiply, folded. The keys are
/// our own data, so SipHash's DoS resistance buys nothing here.
#[derive(Default, Clone, Copy)]
struct KmerHasher(u64);

impl std::hash::Hasher for KmerHasher {
    #[inline(always)]
    fn write(&mut self, bytes: &[u8]) {
        for &b in bytes {
            self.write_u64(u64::from(b));
        }
    }

    #[inline(always)]
    fn write_u64(&mut self, x: u64) {
        let m = u128::from(x ^ self.0) * 0x9E37_79B9_7F4A_7C15;
        self.0 = (m >> 64) as u64 ^ m as u64;
    }

    #[inline(always)]
    fn finish(&self) -> u64 {
        self.0
    }
}

type KmerMap<V> = HashMap<u64, V, std::hash::BuildHasherDefault<KmerHasher>>;

/// Calls `f(key, end)` for every k-mer of dna, where `end` is the index one past its last base.
#[inline(always)]
fn for_each_kmer(dna: &[u8], k: usize, mut f: impl FnMut(u64, usize)) {
    assert!((1..=MAX_K).contains(&k), "k must be in 1..={MAX_K}");
    if dna.len() < k {
        return;
    }
    let mask = if k == MAX_K { u64::MAX } else { (1 << (2 * k)) - 1 };
    let mut key = pack(&dna[..k - 1]);
    for (end, &b) in (k..).zip(&dna[k - 1..]) {
        key = ((key << 2) | code(b)) & mask;
        f(key, end);
    }
}

/// An empty map sized for the k-mers of dna, capped so that long k on huge
/// inputs does not reserve memory up front for keys that may never appear.
fn kmer_map<V>(dna: &[u8], k: usize) -> KmerMap<V> {
    const MAX_PRESIZE: usize = 1 << 16;
    let windows = (dna.len() + 1).saturating_sub(k);
    let distinct = 1usize.checked_shl(2 * k as u32).unwrap_or(usize::MAX);
    KmerMap::with_capacity_and_hasher(windows.min(distinct).min(MAX_PRESIZE), Default::default())
}

/// All k-mers of dna with their counts, most frequent first, then alphabetically. Use a hash map.
fn frequencies(dna: &[u8], k: usize) -> Vec<(&[u8], u32)> {
    // Value: (count, end of the first occurrence), so the k-mer can be returned as a slice of dna.
    let mut counts: KmerMap<(u32, usize)> = kmer_map(dna, k);
    for_each_kmer(dna, k, |key, end| counts.entry(key).or_insert((0, end)).0 += 1);

    let mut out: Vec<(&[u8], u32)> = counts
        .into_values()
        .map(|(n, end)| (&dna[end - k..end], n))
        .collect();
    out.sort_unstable_by(|a, b| b.1.cmp(&a.1).then_with(|| a.0.cmp(b.0)));
    out
}

/// How many times probe occurs in dna (overlaps count): count all k-mers of its length in a hash map.
fn occurrences(dna: &[u8], probe: &str) -> u32 {
    let k = probe.len();
    let mut counts: KmerMap<u32> = kmer_map(dna, k);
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
