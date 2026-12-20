//! Sieve of Eratosthenes: count the primes up to N and find the largest one.
use std::time::Instant;

// BEGIN ALGORITHM
//
// Segmented, odd-only, bit-packed sieve. Bit `j` (global index) stands for the odd number `2j + 1`;
// a set bit means "composite". Each segment is a 32 KiB block of `u64` words so it stays in L1 cache.
// The primes 3..=13 are pre-sieved by copying a precomputed periodic pattern instead of crossing off.

/// Words per segment (32 KiB).
const SEG_WORDS: usize = 4096;
/// Odd candidates per segment.
const SEG_BITS: usize = SEG_WORDS * 64;
/// Primes handled by the periodic pre-sieve pattern.
const PRESIEVE_PRIMES: [usize; 5] = [3, 5, 7, 11, 13];
/// Pattern period in words: the index pattern of each prime p has period p, so a period of
/// 3*5*7*11*13 words (that many times 64 bits) is a multiple of every period.
const PATTERN_WORDS: usize = 3 * 5 * 7 * 11 * 13;

/// A sieving prime together with the global bit index of its next odd multiple.
struct Sieving {
    step: usize,
    next: usize,
}

/// Odd primes `p` with `p <= limit`, via a plain odd-only sieve (limit is at most ~31623 here).
fn odd_primes_up_to(limit: usize) -> Vec<usize> {
    if limit < 3 {
        return Vec::new();
    }
    let len = (limit - 1) / 2 + 1; // index i <-> 2i + 1, for odd values <= limit
    let mut composite = vec![false; len];
    let mut primes = Vec::new();
    for i in 1..len {
        if composite[i] {
            continue;
        }
        let p = 2 * i + 1;
        primes.push(p);
        let mut j = (p * p - 1) / 2;
        while j < len {
            composite[j] = true;
            j += p;
        }
    }
    primes
}

/// One period of the pre-sieve pattern: bit `j` is set iff `2j + 1` is divisible by a pre-sieve prime.
fn presieve_pattern() -> Vec<u64> {
    let mut pattern = vec![0u64; PATTERN_WORDS];
    for p in PRESIEVE_PRIMES {
        let mut j = (p - 1) / 2;
        while j < PATTERN_WORDS * 64 {
            pattern[j / 64] |= 1 << (j % 64);
            j += p;
        }
    }
    pattern
}

/// Fill `seg` with the pre-sieve pattern, starting at pattern word `offset`.
fn fill_from_pattern(seg: &mut [u64], pattern: &[u64], mut offset: usize) {
    let mut filled = 0;
    while filled < seg.len() {
        let take = (seg.len() - filled).min(pattern.len() - offset);
        seg[filled..filled + take].copy_from_slice(&pattern[offset..offset + take]);
        filled += take;
        offset = 0;
    }
}

/// Count the primes p <= n and find the largest one. Returns (count, largest).
fn sieve(n: usize) -> (usize, usize) {
    if n < 2 {
        return (0, 0);
    }
    if n == 2 {
        return (1, 2);
    }

    // Number of odd candidates 1, 3, ..., up to n.
    let total = n.div_ceil(2);

    let mut sieving: Vec<Sieving> = odd_primes_up_to(n.isqrt())
        .into_iter()
        .filter(|&p| p > *PRESIEVE_PRIMES.last().unwrap())
        .map(|p| Sieving { step: p, next: (p * p - 1) / 2 })
        .collect();

    let pattern = presieve_pattern();
    let mut buf = vec![0u64; SEG_WORDS];

    let mut count = 1; // the prime 2
    let mut largest = 2;

    let mut lo = 0;
    while lo < total {
        let bits = SEG_BITS.min(total - lo);
        let hi = lo + bits;
        let seg = &mut buf[..bits.div_ceil(64)];

        fill_from_pattern(seg, &pattern, (lo / 64) % PATTERN_WORDS);
        if lo == 0 {
            seg[0] |= 1; // 1 is not prime
            for p in PRESIEVE_PRIMES {
                let j = (p - 1) / 2;
                seg[j / 64] &= !(1 << (j % 64)); // the pre-sieve primes themselves are prime
            }
        }

        for s in &mut sieving {
            let mut j = s.next;
            while j < hi {
                let k = j - lo;
                seg[k / 64] |= 1 << (k % 64);
                j += s.step;
            }
            s.next = j;
        }

        // Bits past n in the last word are not candidates.
        if bits % 64 != 0 {
            *seg.last_mut().unwrap() |= !0u64 << (bits % 64);
        }

        let seg_count: usize = seg.iter().map(|w| w.count_zeros() as usize).sum();
        if seg_count > 0 {
            count += seg_count;
            let (wi, w) = seg
                .iter()
                .enumerate()
                .rev()
                .find(|&(_, &w)| w != !0)
                .expect("segment has a prime");
            let bit = 63 - (!w).leading_zeros() as usize;
            largest = 2 * (lo + wi * 64 + bit) + 1;
        }

        lo = hi;
    }

    (count, largest)
}
// END ALGORITHM

fn main() {
    let path = std::env::args().nth(1).expect("usage: main INPUT");
    let n: usize = std::fs::read_to_string(path).unwrap().trim().parse().unwrap();

    let start = Instant::now();
    let (count, largest) = sieve(n);
    let elapsed = start.elapsed();

    println!("{count} {largest}");
    eprintln!("time_ns={}", elapsed.as_nanos());
}
