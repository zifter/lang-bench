#!/usr/bin/env python3
"""What the compiler made of a function: disassemble the release binary and count, in the function that holds the
algorithm, the instructions, the calls into bounds-check or panic paths, conditional branches and vector
instructions. Used for 02-base64, where it shows which implementations keep bounds checks in the decoding loop, and for the
hot function of every algorithm in experiments/why-rattle-fast.

    python3 tools/disasm.py ALGO [IMPL...]        # builds with the benchmark flags, prints JSON

The function is found by name (decode, xor_stream, ...); if the compiler inlined it, its caller is used and the
record says so. Counting is by instruction text, so read the listing (--listing) before trusting a number.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness  # noqa: E402

NAMES = {"base64": ["decode"], "chacha20": ["block", "xor_stream", "xorStream"], "sieve": ["sieve"],
         "binary-trees": ["check", "make"], "k-nucleotide": ["count"], "nbody": ["advance"],
         "inflate": ["inflate_block", "inflate", "decompress"]}
# Calls into the paths of a failed runtime check: an index out of bounds, an overflow, a failed slice. Not the
# paths for running out of memory.
PANIC = re.compile(r"panic_bounds_check|panicIndex|panicBounds|panicSlice|goPanicIndex|slice_index_.*fail|"
                   r"core::panicking|runtime\.panic|__ubsan|out_of_bounds|failed_operator", re.I)
VECTOR = re.compile(r"\b(v?p[a-z]+|vmov\w+|vperm\w+|vpshuf\w+|vinserti\w+|vextracti\w+)\b.*%[xy]mm")


def objdump():
    for tool in ("llvm-objdump", "objdump"):
        if shutil.which(tool):
            return tool
    sys.exit("no objdump")


def functions(binary):
    out = subprocess.run([objdump(), "-d", "--no-show-raw-insn", "-C", str(binary)], capture_output=True, text=True).stdout
    funcs, starts, name = {}, [], None
    for line in out.splitlines():
        m = re.match(r"^([0-9a-f]+) <(.+)>:$", line)
        if m:
            name = m.group(2)
            funcs[name] = []
            starts.append((int(m.group(1), 16), name))
        elif name and re.match(r"^\s+[0-9a-f]+:", line):
            funcs[name].append(line.split(":", 1)[1].strip())
    # A position-independent Rust binary calls through its GOT ("call *0x..(%rip) # SLOT"): name the slot's target,
    # from its relocation, so that calls into panic paths are counted
    starts.sort()
    rel = subprocess.run([objdump(), "-R", str(binary)], capture_output=True, text=True).stdout
    slots = {int(m.group(1), 16): int(m.group(2), 16)
             for m in re.finditer(r"^([0-9a-f]+) R_X86_64_RELATIVE\s+\*ABS\*\+0x([0-9a-f]+)", rel, re.M)}

    def owner(addr):
        found = None
        for start, n in starts:
            if start > addr:
                break
            found = n
        return found

    for n, body in funcs.items():
        for k, ins in enumerate(body):
            m = re.match(r"(callq?|jmpq?)\s+\*0x[0-9a-f]+\(%rip\)\s+# (?:0x)?([0-9a-f]+)", ins)
            if m and int(m.group(2), 16) in slots:
                target = owner(slots[int(m.group(2), 16)])
                if target:
                    body[k] = f"{ins} <{target}>"
    return funcs


def pick(funcs, algo):
    for want in NAMES.get(algo, []):
        cands = [n for n in funcs if re.search(rf"(^|[:.]){want}(\(|$|<|::h)", n) and funcs[n]]
        if cands:
            return max(cands, key=lambda n: len(funcs[n])), False
    mains = [n for n in funcs if re.search(r"(^|::|\.)main(\(|$|::h)", n) and funcs[n] and "main.main" != n or n == "main.main"]
    return (max(mains, key=lambda n: len(funcs[n])), True) if mains else (None, True)


def analyse(algo, impl, listing=False, src=None, out_dir=None):
    cmd, _ = harness.build(algo, impl, src=src, out_dir=out_dir)
    return analyse_binary(Path(cmd[0]), algo, impl, listing)


def analyse_binary(binary, algo, impl, listing=False):
    funcs = functions(binary)
    name, inlined = pick(funcs, harness.algo_dir(algo).name[3:])
    body = funcs.get(name, [])
    calls = [i for i in body if re.match(r"(callq?|jmpq?)\b", i)]  # a jump to a panic path is a tail call
    rec = {
        "impl": impl, "function": name, "inlined_into_caller": inlined, "instructions": len(body),
        "panic_calls": sum(1 for i in calls if PANIC.search(i)),
        # A Rattle panic kills the process with SIGILL: the check jumps to a ud2. Rust's panic=abort paths end in
        # calls (counted above), so traps count Rattle's runtime checks
        "traps": sum(1 for i in body if i.startswith("ud2")),
        "panic_targets": sorted({re.sub(r".*<(.+)>.*", r"\1", i) for i in calls if PANIC.search(i)}),
        "conditional_branches": sum(1 for i in body if re.match(r"j(?!mp)\w+", i)),
        "vector_instructions": sum(1 for i in body if VECTOR.search(i)),
        "calls": sorted({t for t in (re.sub(r".*<(.+)>.*", r"\1", i) for i in calls) if "+0x" not in t})[:20],
    }
    if listing:
        rec["listing"] = body
    return rec


def main():
    algo = sys.argv[1]
    args = [a for a in sys.argv[2:] if not a.startswith("--")]
    impls = args or [i for i in harness.impls(algo) if not i.startswith("python")]
    machine = harness.machine_info("disasm").get("machine_type") or harness.platform_tag()
    recs = [{"algo": harness.algo_dir(algo).name[3:], "machine": machine, "isa": harness.ISA_LEVEL,
             **analyse(algo, i, "--listing" in sys.argv)} for i in impls]
    print(json.dumps(recs, indent=1))


if __name__ == "__main__":
    main()
