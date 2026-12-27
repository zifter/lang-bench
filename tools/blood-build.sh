#!/usr/bin/env bash
# Builds one Blood package (a folder with package.blood and main.blood) as a release binary.
#   tools/blood-build.sh PACKAGE_DIR OUT
# LANG_BENCH_BLOOD: the toolchain folder made by tools/install-blood.sh. BLOOD_WORK: where the package is copied before
# the build (default ~/.cache/blood-work); a fixed place keeps Blood's own cache between builds.
# -O3 and x86-64-v3 like the other compiled languages; everything else is Blood's default release build, so
# overflow and bounds checks stay on. Blood compiles through clang: the benchmark's pinned one.
set -euo pipefail
src=$(cd "$1" && pwd)
out=$(realpath -m "$2")
: "${LANG_BENCH_BLOOD:?set LANG_BENCH_BLOOD to the toolchain folder (tools/install-blood.sh)}"
work=${BLOOD_WORK:-$HOME/.cache/blood-work}
export BLOOD_CPU=x86-64-${LANG_BENCH_ISA:-v3} BLOOD_TOOLCHAIN=local BLOOD_OFFLINE=1
[ -z "${CXX:-}" ] || export BLOOD_CC=${BLOOD_CC:-${CXX%++}}
mkdir -p "$work"
rm -rf "$work/app"
cp -R "$src" "$work/app"
cd "$work/app"
rm -f "$out"
"$LANG_BENCH_BLOOD/blood" build app.main --release --opt 3 -o "$out"
