#!/usr/bin/env bash
# Installs the pinned Blood release (toolchains.env) and its source checkout on x86-64 Linux. Blood is unaudited
# pre-alpha software: use a throwaway VM. Needs clang (tools/install-toolchains.sh installs the pinned one).
#   sudo tools/install-blood.sh [DIR]     default DIR=/opt/lang-bench/blood; then export LANG_BENCH_BLOOD=DIR
# DIR/blood and DIR/std-store are the release archive, checked by SHA-256; DIR/src is the source at the same commit
# (the standard library and the documentation the agent may read).
set -euo pipefail
. "$(dirname "$0")/../toolchains.env"
DIR=${1:-/opt/lang-bench/blood}
[ "$(uname -sm)" = "Linux x86_64" ] || { echo "this installer is for x86-64 Linux" >&2; exit 1; }
grep -qw avx2 /proc/cpuinfo || { echo "Blood needs a CPU with AVX2" >&2; exit 1; }

archive=blood-$BLOOD_VERSION-linux-x86_64.tar.gz
mkdir -p "$DIR"
if [ ! -x "$DIR/blood" ]; then
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  curl -fsSL -o "$tmp/$archive" "https://github.com/anomalyco/blood/releases/download/v$BLOOD_VERSION/$archive"
  echo "$BLOOD_LINUX_X86_64_SHA256  $tmp/$archive" | sha256sum -c --quiet -
  tar -xzf "$tmp/$archive" -C "$DIR"
fi
if [ ! -d "$DIR/src/.git" ]; then
  git init -q "$DIR/src"
  git -C "$DIR/src" remote add origin https://github.com/anomalyco/blood
fi
git -C "$DIR/src" fetch -q --depth 1 origin "$BLOOD_COMMIT"
git -C "$DIR/src" checkout -q "$BLOOD_COMMIT"
chmod -R a+rX "$DIR"
BLOOD_TOOLCHAIN=local "$DIR/blood" --version
echo "LANG_BENCH_BLOOD=$DIR"
