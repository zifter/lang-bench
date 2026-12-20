//! k-nucleotide: count the k-mers of a DNA string with a hash map.
use std::collections::HashMap;
use std::time::Instant;

// BEGIN ALGORITHM
const PROBES: [&str; 5] = ["GGT", "GGTA", "GGTATT", "GGTATTTTAATT", "GGTATTTTAATTTATAGT"];

/// 2-bit code of a base, in alphabetical order: A=0, C=1, G=2, T=3.
/// (A=0x41, C=0x43, G=0x47, T=0x54: bits 1..=3 folded together give a branch-free mapping.)
#[inline(always)]
fn base_code(b: u8) -> u64 {
    u64::from(((b >> 1) ^ (b >> 2)) & 3)
}

/// Yields `(start, code)` for every k-mer of `dna`, where `code` packs the k bases two bits each
/// (first base most significant), so codes of equal-length k-mers order like the strings.
/// Requires 1 <= k <= 32.
fn kmer_codes(dna: &[u8], k: usize) -> impl Iterator<Item = (usize, u64)> + '_ {
    assert!((1..=32).contains(&k), "k-mer length {k} does not fit in 64 bits");
    let mask = if k == 32 { u64::MAX } else { (1u64 << (2 * k)) - 1 };
    let (prefix, rest) = dna.split_at(dna.len().min(k - 1));
    let seed = prefix.iter().fold(0u64, |c, &b| (c << 2) | base_code(b));
    rest.iter().enumerate().scan(seed, move |code, (i, &b)| {
        *code = ((*code << 2) | base_code(b)) & mask;
        Some((i, *code))
    })
}

/// Hasher for packed k-mer codes: a 64x64->128 multiply folded back to 64 bits, which spreads
/// every input bit over both the low (bucket index) and high (control byte) bits the table uses.
#[derive(Default)]
struct KmerHasher(u64);

impl std::hash::Hasher for KmerHasher {
    #[inline(always)]
    fn write_u64(&mut self, x: u64) {
        let p = u128::from(x ^ self.0) * 0x9E37_79B9_7F4A_7C15_u128;
        self.0 = (p as u64) ^ ((p >> 64) as u64);
    }

    fn write(&mut self, bytes: &[u8]) {
        for &b in bytes {
            self.write_u64(u64::from(b));
        }
    }

    #[inline(always)]
    fn finish(&self) -> u64 {
        self.0
    }
}

type KmerMap<V> = HashMap<u64, V, std::hash::BuildHasherDefault<KmerHasher>>;

/// Initial table capacity: distinct k-mers are bounded by both the window count and 4^k.
fn capacity(dna: &[u8], k: usize) -> usize {
    let windows = (dna.len() + 1).saturating_sub(k);
    if k < 16 { windows.min(1 << (2 * k)) } else { windows }
}

/// All k-mers of dna with their counts, most frequent first, then alphabetically. Use a hash map.
fn frequencies(dna: &[u8], k: usize) -> Vec<(&[u8], u32)> {
    // Value: (count, start of first occurrence), so the k-mer can be returned as a slice of dna.
    let mut counts: KmerMap<(u32, usize)> = KmerMap::default();
    counts.reserve(capacity(dna, k));
    for (pos, code) in kmer_codes(dna, k) {
        counts.entry(code).or_insert((0, pos)).0 += 1;
    }
    let mut entries: Vec<(u64, u32, usize)> =
        counts.into_iter().map(|(code, (n, pos))| (code, n, pos)).collect();
    // Codes order like the k-mer strings, so this is "count descending, then k-mer ascending".
    entries.sort_unstable_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(&b.0)));
    entries.into_iter().map(|(_, n, pos)| (&dna[pos..pos + k], n)).collect()
}

/// How many times probe occurs in dna (overlaps count): count all k-mers of its length in a hash map.
fn occurrences(dna: &[u8], probe: &str) -> u32 {
    let k = probe.len();
    if k == 0 || k > dna.len() {
        return 0;
    }
    let mut counts: KmerMap<u32> = KmerMap::default();
    counts.reserve(capacity(dna, k));
    for (_, code) in kmer_codes(dna, k) {
        *counts.entry(code).or_insert(0) += 1;
    }
    let (_, key) = kmer_codes(probe.as_bytes(), k).next().expect("a probe is exactly one k-mer");
    counts.get(&key).copied().unwrap_or(0)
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
