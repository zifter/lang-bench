# Anthropic's own zlib benchmark, rerun

Anthropic's verified zlib in Rattle ships with a benchmark (`examples/zlib/benchmark/run.sh` in the Rattle repository,
commit pinned in `tools/install-rattle.sh`). It builds their codecs and the C and Rust libraries they compare against,
and times them on the Silesia corpus. We ran it unchanged on a Google Cloud VM:

    CORES=0,1,2,3 REPEATS=1 FILES=silesia ./run.sh <workdir>

One process per physical core (cores 0-3 of 4 physical, 8 vCPUs), one repeat (their script's minimum: the full run
took about 1.5 hours). `report.md` is their report; `timings.csv` holds every timing; `machine.txt` is the machine
record their script writes.

Decoding, their own "Lead" tables (their speed over another's, geometric mean over inputs, 95% range):

| Format, process | rattle-assembly / libdeflate | rattle-faster / libdeflate | rattle-lean-zip / libdeflate |
|---|---|---|---|
| zlib, warm      | 1.59 (1.42–1.78) | 1.56 (1.39–1.74) | 0.84 |
| raw, warm       | 1.62 (1.45–1.82) | 1.62 (1.45–1.82) | 0.85 |
| zlib, fresh     | 1.41 (1.29–1.54) | 1.40 (1.28–1.52) | 0.85 |

Only on C4D (AMD EPYC 9B45). Our own harness measures their inflate (`07-inflate/rattle/variants/anthropic`) on all
three machine types.
