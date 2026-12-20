#!/usr/bin/env bash
# Builds the Rattle toolchain from a pinned commit of github.com/anthropics/rattle on x86-64 Linux.
# Takes 4-8 hours and needs ~32 GiB of memory (see rattle/README.md upstream). Idempotent: reruns skip done steps.
#
#   tools/install-rattle.sh [PREFIX]     # default PREFIX=$HOME/rattle; the compiler ends up in $PREFIX/rattle/build/rattle
set -euo pipefail
RATTLE_COMMIT=3237c1496bb7566637d2bacf51c67d8c984d4e56
BAZELISK_VERSION=v1.27.0
PREFIX=${1:-$HOME/rattle}

[ "$(uname -sm)" = "Linux x86_64" ] || { echo "Rattle builds only on x86-64 Linux" >&2; exit 1; }
grep -qw avx2 /proc/cpuinfo || { echo "Rattle needs a CPU with AVX2" >&2; exit 1; }

if ! command -v gcc >/dev/null || ! command -v git >/dev/null; then
  sudo apt-get update -qq
  sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq build-essential git curl ca-certificates python3 zstd >/dev/null
fi
if ! command -v bazel >/dev/null; then
  sudo curl -fsSL -o /usr/local/bin/bazel "https://github.com/bazelbuild/bazelisk/releases/download/$BAZELISK_VERSION/bazelisk-linux-amd64"
  sudo chmod +x /usr/local/bin/bazel
fi
if ! command -v rustup >/dev/null && [ ! -x "$HOME/.cargo/bin/rustup" ]; then
  curl -fsSL https://sh.rustup.rs | sh -s -- -y --default-toolchain none --profile minimal
fi
export PATH=$HOME/.cargo/bin:$PATH

if [ ! -d "$PREFIX/.git" ]; then
  git init -q "$PREFIX"
  git -C "$PREFIX" remote add origin https://github.com/anthropics/rattle
fi
git -C "$PREFIX" fetch -q --depth 1 origin "$RATTLE_COMMIT"
git -C "$PREFIX" checkout -q "$RATTLE_COMMIT"

cd "$PREFIX/rattle"
if [ -x build/rattle ]; then
  echo "already built: $PREFIX/rattle/build/rattle"
else
  (cd ../antt && rustup show active-toolchain >/dev/null && rustup target add x86_64-unknown-linux-musl)
  ./bootstrap.sh
fi
sha256sum build/rattle
echo "RATTLE_HOME=$PREFIX rattle commit $RATTLE_COMMIT"
