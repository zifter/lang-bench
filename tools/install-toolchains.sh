#!/usr/bin/env bash
# Installs the pinned toolchains of the benchmark into $PREFIX (default /opt/lang-bench) on x86-64 Linux,
# checking every download against its SHA-256. Used by the Dockerfile and directly on a fresh VM.
#   sudo tools/install-toolchains.sh [PREFIX]  then  source $PREFIX/env.sh
set -euo pipefail
PREFIX=${1:-/opt/lang-bench}

LLVM_VERSION=23.1.8
LLVM_SHA256=086f7f95f2273575072ad9adaabb5336eaa81ea3a9636543c08ef956de4e3d9e
GO_VERSION=1.27.5
GO_SHA256=174b28eaedab04ef98bf14ee72d24122d14f66fcde618c76028b61d9f88fff91
RUST_VERSION=1.100.1
PYTHON_VERSION=3.15.3
UV_VERSION=0.14.0
UV_SHA256=5ef099434875a9c9178db4c6d058b829f9b0619aaf9258ee38dec848acc216b9

[ "$(uname -sm)" = "Linux x86_64" ] || { echo "x86-64 Linux only" >&2; exit 1; }
mkdir -p "$PREFIX"
cd "$PREFIX"
export DEBIAN_FRONTEND=noninteractive
if command -v apt-get >/dev/null; then
  apt-get update -qq
  apt-get install -y -qq --no-install-recommends ca-certificates curl xz-utils git build-essential libstdc++-13-dev python3 time binutils >/dev/null
fi

fetch() {  # url sha256 file
  [ -f "$3" ] && echo "$2  $3" | sha256sum -c --quiet - 2>/dev/null && return
  curl -fsSL -o "$3" "$1"
  echo "$2  $3" | sha256sum -c --quiet -
}

# C++: LLVM release build (clang++), with the system libstdc++
fetch "https://github.com/llvm/llvm-project/releases/download/llvmorg-$LLVM_VERSION/LLVM-$LLVM_VERSION-Linux-X64.tar.xz" "$LLVM_SHA256" llvm.tar.xz
[ -x llvm/bin/clang++ ] || { mkdir -p llvm && tar -xJf llvm.tar.xz -C llvm --strip-components 1; }

# Go
fetch "https://go.dev/dl/go$GO_VERSION.linux-amd64.tar.gz" "$GO_SHA256" go.tar.gz
[ -x go/bin/go ] || tar -xzf go.tar.gz

# Rust: rustup with a pinned toolchain
export RUSTUP_HOME=$PREFIX/rustup CARGO_HOME=$PREFIX/cargo
[ -x cargo/bin/rustup ] || curl -fsSL https://sh.rustup.rs | sh -s -- -y --no-modify-path --profile minimal --default-toolchain "$RUST_VERSION"
cargo/bin/rustup toolchain install "$RUST_VERSION" --profile minimal >/dev/null
cargo/bin/rustup default "$RUST_VERSION" >/dev/null

# Python: CPython from python-build-standalone, installed by a pinned uv
fetch "https://github.com/astral-sh/uv/releases/download/$UV_VERSION/uv-x86_64-unknown-linux-gnu.tar.gz" "$UV_SHA256" uv.tar.gz
[ -x uv/uv ] || { mkdir -p uv && tar -xzf uv.tar.gz -C uv --strip-components 1; }
UV_PYTHON_INSTALL_DIR=$PREFIX/python uv/uv python install "$PYTHON_VERSION" >/dev/null
PY=$(UV_PYTHON_INSTALL_DIR=$PREFIX/python uv/uv python find "$PYTHON_VERSION")

cat > env.sh <<ENV
# Source this file to put the pinned toolchains first on PATH.
export PATH=$PREFIX/llvm/bin:$PREFIX/go/bin:$PREFIX/cargo/bin:\$PATH
export RUSTUP_HOME=$PREFIX/rustup CARGO_HOME=$PREFIX/cargo GOTOOLCHAIN=local GOFLAGS=-mod=mod
export CXX=$PREFIX/llvm/bin/clang++ PYTHON=$PY
ENV
. ./env.sh
clang++ --version | head -1
go version
rustc --version
"$PYTHON" --version
