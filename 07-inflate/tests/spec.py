r"""Decompress a raw DEFLATE stream (RFC 1951): stored, fixed-Huffman and dynamic-Huffman blocks.

Input: a file holding one raw DEFLATE stream (no zlib or gzip wrapper). Output: the decompressed bytes, exactly.
The stream ends with the final block; padding bits and any bytes after it are ignored. If the stream is malformed,
the output is the line "invalid input\n" instead, and the program must not crash. Malformed means any of: block
type 3, a stored block whose LEN and NLEN don't match, a stream that ends before its final block does, an
over-subscribed set of code lengths, a code-length repeat with nothing to repeat or that runs past the end, a
literal/length symbol 286 or 287 or a distance symbol 30 or 31, or a distance farther back than the output so far.
(Incomplete Huffman codes are not tested: decoders differ on them.)

The benchmark inputs are files of the Canterbury and Silesia corpora (downloads pinned by SHA-256), compressed at
level 6 by the zlib inside the pinned CPython; every fixture's hash is in tests/SHA256SUMS."""
import hashlib
import io
import os
import tarfile
import time
import urllib.error
import urllib.request
import zipfile
import zlib
from pathlib import Path

SIZES = {"S": "cantrbry/alice29.txt", "M": "silesia/dickens", "L": "silesia/mozilla"}
OUTPUT_BYTES = {"S": 152089, "M": 10192446, "L": 51220480}  # decompressed sizes, for throughput
INVALID = b"invalid input\n"
# The official download first, then the Internet Archive's copy of the same file (the university servers sometimes
# answer 403 or 503). Either way the archive must match the pinned SHA-256.
WAYBACK = "https://web.archive.org/web/{stamp}id_/{url}"
CORPORA = {
    "cantrbry": ("https://corpus.canterbury.ac.nz/resources/cantrbry.tar.gz", "20261208120527",
                 "f140e8a5b73d3f53198555a63bfb827889394a42f20825df33c810c3d5e3f8fb"),
    "silesia": ("https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip", "20261118141201",
                "0626e25f45c0ffb5dc801f13b7c82a3b75743ba07e3a71835a41e3d9f63c77af"),
}
CACHE = Path(__file__).resolve().parents[2] / ".cache" / "corpus"


def corpus_file(name):
    """One file of a corpus, downloaded once into .cache/corpus and checked against the pinned SHA-256."""
    corpus, member = name.split("/", 1)
    url, stamp, sha = CORPORA[corpus]
    archive = CACHE / url.rsplit("/", 1)[1]
    if not archive.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        errors = []
        for src in (url, WAYBACK.format(stamp=stamp, url=url)):
            data = _download(src, errors)
            if data is None:
                continue
            if hashlib.sha256(data).hexdigest() == sha:
                break
            errors.append(f"{src}: SHA-256 differs from the pinned one")
        else:
            raise SystemExit("cannot download " + corpus + ":\n  " + "\n  ".join(errors))
        archive.write_bytes(data)
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as z:
            return z.read(member)
    with tarfile.open(archive) as t:
        return t.extractfile(member).read()


def _download(url, errors, attempts=3):
    """The bytes at url, or None (with the reason appended to errors) after a few tries."""
    req = urllib.request.Request(url, headers={"User-Agent": "lang-bench-fixtures/1.0"})  # one site refuses Python's default agent
    for attempt in range(attempts):
        try:
            return urllib.request.urlopen(req, timeout=300).read()
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt == attempts - 1:
                errors.append(f"{url}: {e}")
                return None
            time.sleep(15 * 2 ** attempt)


def deflate(data, level=6):
    c = zlib.compressobj(level, zlib.DEFLATED, -15, 9)
    return c.compress(data) + c.flush()


def bench_input(size):
    return deflate(corpus_file(size))


def _stored(data, final=True):
    n = len(data)
    return bytes([1 if final else 0]) + n.to_bytes(2, "little") + (n ^ 0xFFFF).to_bytes(2, "little") + data


def public_cases():
    text = corpus_file("cantrbry/fields.c")
    lisp = corpus_file("cantrbry/grammar.lsp")
    good = deflate(b"hello hello hello hello world", 9)
    return {
        "empty-stored": _stored(b""),
        "empty-fixed": deflate(b"", 1),
        "stored-two-blocks": _stored(b"first block, ", final=False) + _stored(b"second block"),
        "fixed-short": deflate(b"abc", 6),
        "fixed-repeats": deflate(b"ab" * 300, 1),
        "dynamic-fields-c-1": deflate(text, 1),
        "dynamic-fields-c-9": deflate(text, 9),
        "dynamic-grammar-6": deflate(lisp, 6),
        "far-distance": deflate(bytes(range(256)) * 130 + b"tail", 9),
        "all-bytes-stored": deflate(os.urandom(0) + bytes(range(256)) * 40, 0),
        "trailing-bytes": deflate(b"ends early", 6) + b"\x00garbage",
        "bad-block-type": b"\x07\x00",
        "bad-stored-nlen": b"\x01\x05\x00\x00\x00hello",
        "truncated": good[: len(good) // 2],
        "truncated-stored": _stored(b"0123456789")[:-4],
        "empty-input": b"",
        "distance-too-far": bytes([0x63, 0x00, 0x42, 0x00, 0x00]),
        "oversubscribed": bytes.fromhex("05e093244992244992000000"),  # 19 code-length codes, all of length 1
    }


def hidden_cases(seed):
    import random
    r = random.Random(seed)
    files = ["cantrbry/asyoulik.txt", "cantrbry/cp.html", "cantrbry/sum", "cantrbry/kennedy.xls", "cantrbry/ptt5"]
    out = {}
    for i, f in enumerate(r.sample(files, 3)):
        out[f"corpus{i}"] = deflate(corpus_file(f)[: r.randint(1, 200_000)], r.choice([1, 4, 6, 9]))
    blob = deflate(r.randbytes(5000) * 3, 6)
    cut = bytearray(blob)
    cut[r.randrange(2, len(cut))] ^= 0xFF  # a flipped byte: valid or not, every decoder must agree with zlib
    out["random-repeats"] = blob
    out["flipped-byte"] = bytes(cut)
    return out


def reference(inp: bytes) -> bytes:
    d = zlib.decompressobj(-15)
    try:
        out = d.decompress(inp) + d.flush()
    except zlib.error:
        return INVALID
    if not d.eof:  # ran out of input before the final block ended
        return INVALID
    return out
