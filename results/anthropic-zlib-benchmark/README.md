# Anthropic's own zlib benchmark, rerun

Anthropic's verified zlib in Rattle ships with a benchmark (`examples/zlib/benchmark/run.sh` in the Rattle repository,
commit pinned in `tools/install-rattle.sh`). It builds their codecs and the C and Rust libraries they compare against,
and times them on the Silesia corpus. We ran it unchanged on Google Cloud VMs of the three machine types:

    CORES=0,1,2,3 REPEATS=1 FILES=silesia ./run.sh <workdir>

One process per physical core (cores 0-3 of 4 physical, 8 vCPUs), one repeat (their script's minimum: the full run
took about 1.5 hours). `report.md` is their report; `timings.csv` holds every timing; `machine.txt` is the machine
record their script writes.

Decoding, their own "Lead" tables: their speed over libdeflate's, geometric mean over inputs, per machine type
(C4 Intel Emerald Rapids, C4D AMD Turin, C3 Intel Sapphire Rapids):

| Decoder | Format, process | C4 | C4D | C3 |
|---|---|---|---|---|
| rattle-assembly (AVX-512 assembly) | zlib, warm | 1.50 | 1.59 | 1.52 |
| | raw, warm | 1.58 | 1.62 | 1.56 |
| | zlib, fresh process | 1.33 | 1.41 | 1.35 |
| rattle-faster (the default, no assembly) | zlib, warm | 1.46 | 1.56 | 1.46 |
| | raw, warm | 1.57 | 1.62 | 1.56 |
| | zlib, fresh process | 1.30 | 1.40 | 1.31 |

Our own harness measures rattle-faster (`07-inflate/rattle/variants/anthropic`) on the same three machine types.
The run needs room: run.sh unpacks every downloaded source archive whatever FILES says, more than 50 GB of disk.
