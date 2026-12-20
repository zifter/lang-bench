"""Shared input generation: deterministic bytes from a fixed seed (random.Random, Mersenne Twister).

Every fixture's SHA-256 is recorded in the algorithm's tests/SHA256SUMS, so a change of the generator
(or of Python's random module) is caught instead of silently changing the inputs."""
import random


def rand_bytes(seed: int, n: int) -> bytes:
    return random.Random(seed).randbytes(n)


DNA = bytes.maketrans(bytes(range(256)), b"ACGT" * 64)


def dna(seed: int, n: int) -> bytes:
    """n bases, each of A, C, G, T with probability 1/4, independent."""
    return rand_bytes(seed, n).translate(DNA)
