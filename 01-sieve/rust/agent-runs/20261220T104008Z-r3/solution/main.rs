//! Sieve of Eratosthenes: count the primes up to N and find the largest one.
use std::time::Instant;

// BEGIN ALGORITHM
//
// Segmented, odd-only, bit-packed sieve. Global bit `i` stands for the odd number `2 * i + 1`.
// Each segment is a fixed-size array of words sized to stay in L1 cache. Multiples of the
// smallest odd primes are removed by copying a precomputed periodic pattern instead of being
// crossed off one by one.

/// Words per segment (32 KiB: fits in L1 data cache).
const SEGMENT_WORDS: usize = 4096;
const SEGMENT_BITS: usize = SEGMENT_WORDS * 64;

/// Odd primes whose multiples are removed by the presieve pattern.
const PRESIEVE_PRIMES: [usize; 5] = [3, 5, 7, 11, 13];
/// Pattern period in words: 64 * PERIOD bits is a multiple of every presieve prime.
const PRESIEVE_PERIOD: usize = 3 * 5 * 7 * 11 * 13;

type Segment = [u64; SEGMENT_WORDS];

/// Bit pattern (indexed by global word index modulo the period) with the odd multiples of the
/// presieve primes cleared, including the primes themselves.
fn presieve_pattern() -> Vec<u64> {
    let bits = PRESIEVE_PERIOD * 64;
    let mut pattern = vec![!0u64; PRESIEVE_PERIOD];
    for p in PRESIEVE_PRIMES {
        // Odd m = 2i + 1 is divisible by p exactly when i ≡ (p - 1) / 2 (mod p).
        for i in ((p - 1) / 2..bits).step_by(p) {
            pattern[i / 64] &= !(1u64 << (i % 64));
        }
    }
    pattern
}

/// Odd primes in [3, limit], via a plain sieve (limit is at most ~31623 here).
fn small_odd_primes(limit: usize) -> Vec<usize> {
    if limit < 3 {
        return Vec::new();
    }
    // is_composite[i] refers to 2i + 1.
    let len = (limit - 1) / 2 + 1;
    let mut is_composite = vec![false; len];
    let mut primes = Vec::new();
    for i in 1..len {
        if is_composite[i] {
            continue;
        }
        let p = 2 * i + 1;
        primes.push(p);
        for j in ((p * p - 1) / 2..len).step_by(p) {
            is_composite[j] = true;
        }
    }
    primes
}

/// A sieving prime and the offset of its next odd multiple relative to the current segment.
struct Sieving {
    step: usize,
    next: usize,
}

/// Clear every `step`-th bit of the segment starting at bit `j`; returns the first offset past it.
#[inline]
fn cross_off(seg: &mut Segment, mut j: usize, step: usize) -> usize {
    while j < SEGMENT_BITS {
        seg[j / 64] &= !(1u64 << (j % 64));
        j += step;
    }
    j
}

/// Count the primes p <= n and find the largest one. Returns (count, largest).
fn sieve(n: usize) -> (usize, usize) {
    if n < 2 {
        return (0, 0);
    }
    // Bits 0..total_bits cover the odd numbers 1..=n (or n - 1).
    let total_bits = (n + 1) / 2;
    let pattern = presieve_pattern();

    let mut sieving: Vec<Sieving> = small_odd_primes(n.isqrt())
        .into_iter()
        .filter(|p| !PRESIEVE_PRIMES.contains(p))
        .map(|p| Sieving { step: p, next: (p * p - 1) / 2 })
        .collect();

    let mut count = 1; // the prime 2
    let mut largest = 2;
    let mut seg: Box<Segment> = vec![0u64; SEGMENT_WORDS]
        .into_boxed_slice()
        .try_into()
        .expect("segment length");

    let mut lo = 0;
    while lo < total_bits {
        // Presieve: copy the periodic pattern, starting at global word lo / 64.
        let mut k = (lo / 64) % PRESIEVE_PERIOD;
        for word in seg.iter_mut() {
            *word = pattern[k];
            k += 1;
            if k == PRESIEVE_PERIOD {
                k = 0;
            }
        }
        if lo == 0 {
            seg[0] &= !1; // 1 is not prime
            for p in PRESIEVE_PRIMES {
                let i = (p - 1) / 2;
                seg[i / 64] |= 1u64 << (i % 64); // the presieve primes themselves are prime
            }
        }

        for s in sieving.iter_mut() {
            // `cross_off` is a no-op when the first multiple (p*p) lies beyond this segment.
            s.next = cross_off(&mut seg, s.next, s.step) - SEGMENT_BITS;
        }

        // Only bits below total_bits are meaningful.
        let valid_bits = (total_bits - lo).min(SEGMENT_BITS);
        let full_words = valid_bits / 64;
        let tail_bits = valid_bits % 64;
        let mut used_words = full_words;
        if tail_bits != 0 {
            seg[full_words] &= (1u64 << tail_bits) - 1;
            used_words += 1;
        }
        let words = &seg[..used_words];
        count += words.iter().map(|w| w.count_ones() as usize).sum::<usize>();
        if let Some((w, &word)) = words.iter().enumerate().rev().find(|(_, w)| **w != 0) {
            let i = lo + w * 64 + (63 - word.leading_zeros() as usize);
            largest = 2 * i + 1;
        }

        lo += SEGMENT_BITS;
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
