//! Sieve of Eratosthenes: count the primes up to N and find the largest one.
use std::time::Instant;

// BEGIN ALGORITHM
// Odd-only, bit-packed, segmented sieve.
//
// Bit `i` of the (conceptual) global bit array stands for the odd number `2 * i + 1`; a set bit
// means "still a prime candidate". The range is processed in cache-sized segments. Each segment is
// first filled from a precomputed pattern that already has the multiples of the small primes
// 3..=13 removed, then the remaining sieving primes (17..=sqrt(n)) cross off their odd multiples.

/// Small odd primes handled by the pre-sieve pattern instead of explicit crossing off.
const PRESIEVE_PRIMES: [usize; 5] = [3, 5, 7, 11, 13];
/// Product of `PRESIEVE_PRIMES`. The bit pattern repeats every this many bits, and because
/// `64 * PRESIEVE_PERIOD` is a multiple of it, also every this many 64-bit words.
const PRESIEVE_PERIOD: usize = 3 * 5 * 7 * 11 * 13;
/// Segment size in 64-bit words (128 KiB, sized to sit comfortably in L2).
const SEGMENT_WORDS: usize = 1 << 14;
const SEGMENT_BITS: usize = SEGMENT_WORDS * 64;

/// Plain odd-only byte sieve returning all odd primes <= `limit`.
fn small_odd_primes(limit: usize) -> Vec<usize> {
    let mut composite = vec![false; limit + 1];
    let mut primes = Vec::new();
    for i in (3..=limit).step_by(2) {
        if !composite[i] {
            primes.push(i);
            for j in (i * i..=limit).step_by(2 * i) {
                composite[j] = true;
            }
        }
    }
    primes
}

/// `PRESIEVE_PERIOD` words where global bit `i` (word `i / 64`, bit `i % 64`) is clear iff
/// `2 * i + 1` is divisible by one of `PRESIEVE_PRIMES`. Global word `w` equals pattern word
/// `w % PRESIEVE_PERIOD`.
fn presieve_pattern() -> Vec<u64> {
    let mut pattern = vec![u64::MAX; PRESIEVE_PERIOD];
    let total_bits = PRESIEVE_PERIOD * 64;
    for &p in &PRESIEVE_PRIMES {
        // Odd multiples of p: 2i + 1 = p * (2k + 1)  <=>  i = p * k + (p - 1) / 2.
        for i in ((p - 1) / 2..total_bits).step_by(p) {
            pattern[i / 64] &= !(1u64 << (i % 64));
        }
    }
    pattern
}

/// Floor of the square root of `n`.
fn isqrt(n: usize) -> usize {
    let mut r = (n as f64).sqrt() as usize;
    while r * r > n {
        r -= 1;
    }
    while (r + 1) * (r + 1) <= n {
        r += 1;
    }
    r
}

/// Count the primes p <= n and find the largest one. Returns (count, largest).
fn sieve(n: usize) -> (usize, usize) {
    const SMALL_PRIMES: [usize; 6] = [2, 3, 5, 7, 11, 13];
    if n < 17 {
        let small = SMALL_PRIMES.iter().filter(|&&p| p <= n);
        return (small.clone().count(), small.max().copied().unwrap_or(0));
    }

    // Bits 0..total_bits cover the odd numbers 1..=n.
    let total_bits = (n - 1) / 2 + 1;

    let pattern = presieve_pattern();
    let sieving_primes: Vec<usize> = small_odd_primes(isqrt(n))
        .into_iter()
        .filter(|&p| p > PRESIEVE_PRIMES[PRESIEVE_PRIMES.len() - 1])
        .collect();
    // Next bit index to cross off for each sieving prime, starting at p * p.
    let mut next: Vec<usize> = sieving_primes.iter().map(|&p| (p * p - 1) / 2).collect();

    let mut words = vec![0u64; SEGMENT_WORDS];
    // The pattern clears 3..=13 themselves (and 2 is never represented), so count them up front.
    let mut count = SMALL_PRIMES.len();
    let mut largest = 13;

    let mut seg_start = 0;
    while seg_start < total_bits {
        let seg_bits = SEGMENT_BITS.min(total_bits - seg_start);
        let seg_end = seg_start + seg_bits;
        let seg_words = seg_bits.div_ceil(64);
        let seg = &mut words[..seg_words];

        // Fill from the pre-sieve pattern (seg_start is a multiple of 64).
        let mut src = (seg_start / 64) % PRESIEVE_PERIOD;
        let mut filled = 0;
        while filled < seg_words {
            let take = (seg_words - filled).min(PRESIEVE_PERIOD - src);
            seg[filled..filled + take].copy_from_slice(&pattern[src..src + take]);
            filled += take;
            src = 0;
        }
        if seg_start == 0 {
            seg[0] &= !1; // 1 is not prime.
        }

        for (&p, j) in sieving_primes.iter().zip(next.iter_mut()) {
            if *j >= seg_end {
                continue;
            }
            let mut k = *j - seg_start;
            while k < seg_bits {
                seg[k / 64] &= !(1u64 << (k % 64));
                k += p;
            }
            *j = seg_start + k;
        }

        // Clear padding bits beyond n in the final partial word.
        let tail = seg_bits % 64;
        if tail != 0 {
            seg[seg_words - 1] &= (1u64 << tail) - 1;
        }

        count += seg.iter().map(|w| w.count_ones() as usize).sum::<usize>();
        if let Some(w) = seg.iter().rposition(|&w| w != 0) {
            let bit = seg_start + w * 64 + 63 - seg[w].leading_zeros() as usize;
            largest = 2 * bit + 1;
        }

        seg_start = seg_end;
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
