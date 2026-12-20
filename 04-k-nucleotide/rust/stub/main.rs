//! k-nucleotide: count the k-mers of a DNA string with a hash map.
use std::collections::HashMap;
use std::time::Instant;

// BEGIN ALGORITHM
const PROBES: [&str; 5] = ["GGT", "GGTA", "GGTATT", "GGTATTTTAATT", "GGTATTTTAATTTATAGT"];

/// All k-mers of dna with their counts, most frequent first, then alphabetically. Use a hash map.
fn frequencies(dna: &[u8], k: usize) -> Vec<(&[u8], u32)> {
    todo!("implement")
}

/// How many times probe occurs in dna (overlaps count): count all k-mers of its length in a hash map.
fn occurrences(dna: &[u8], probe: &str) -> u32 {
    todo!("implement")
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
