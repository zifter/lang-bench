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
# C libraries for 07-inflate (the versions of Rattle's own zlib benchmark, examples/zlib/benchmark/sources.txt)
LIBDEFLATE_SHA256=bba03fffc5538576213675ce6968fcff6ce2e67d82e4d5febea2d05f9f13cf85   # v1.26 tag archive
ZLIB_SHA256=02dd159783677a749c04adbdd02b55b8a2bcc7e054f51b76b549199a916ad584         # 1.4
ZLIBNG_SHA256=f9c65aa9c852eb8255b636fd9f07ce1c406f061ec19a2e7d508b318ca0c907d1       # 2.3.3 tag archive

[ "$(uname -sm)" = "Linux x86_64" ] || { echo "x86-64 Linux only" >&2; exit 1; }
mkdir -p "$PREFIX"
cd "$PREFIX"
export DEBIAN_FRONTEND=noninteractive
if command -v apt-get >/dev/null; then
  apt-get update -qq
  apt-get install -y -qq --no-install-recommends ca-certificates curl xz-utils git build-essential libstdc++-13-dev python3 time binutils cmake make >/dev/null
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

# libdeflate, zlib and zlib-ng as static libraries, once for x86-64-v3 (the common series) and once for v4 (AVX-512)
fetch "https://github.com/ebiggers/libdeflate/archive/refs/tags/v1.26.tar.gz" "$LIBDEFLATE_SHA256" libdeflate.tar.gz
fetch "https://github.com/madler/zlib/releases/download/v1.4/zlib-1.4.tar.gz" "$ZLIB_SHA256" zlib.tar.gz
fetch "https://github.com/zlib-ng/zlib-ng/archive/refs/tags/2.3.3.tar.gz" "$ZLIBNG_SHA256" zlib-ng.tar.gz
CC=$PREFIX/llvm/bin/clang
for isa in v3 v4; do
  out=$PREFIX/libs/$isa
  [ -f "$out/libdeflate/lib/libdeflate.a" ] && [ -f "$out/zlib/lib/libz.a" ] && [ -f "$out/zlib-ng/lib/libz.a" ] && continue
  flags="-O3 -march=x86-64-$isa"
  work=$(mktemp -d)
  tar -xzf libdeflate.tar.gz -C "$work"; tar -xzf zlib.tar.gz -C "$work"; tar -xzf zlib-ng.tar.gz -C "$work"
  cmake -S "$work"/libdeflate-1.26 -B "$work/b1" -DCMAKE_C_COMPILER="$CC" -DCMAKE_C_FLAGS="$flags" -DCMAKE_BUILD_TYPE=Release \
    -DLIBDEFLATE_BUILD_SHARED_LIB=OFF -DLIBDEFLATE_BUILD_GZIP=OFF -DCMAKE_INSTALL_PREFIX="$out/libdeflate" >/dev/null
  cmake --build "$work/b1" -j >/dev/null && cmake --install "$work/b1" >/dev/null
  (cd "$work"/zlib-1.4 && CC="$CC" CFLAGS="$flags" ./configure --static --prefix="$out/zlib" >/dev/null && make -j >/dev/null && make install >/dev/null)
  cmake -S "$work"/zlib-ng-2.3.3 -B "$work/b3" -DCMAKE_C_COMPILER="$CC" -DCMAKE_C_FLAGS="$flags" -DCMAKE_BUILD_TYPE=Release \
    -DZLIB_COMPAT=ON -DBUILD_SHARED_LIBS=OFF -DZLIB_ENABLE_TESTS=OFF -DWITH_GTEST=OFF -DCMAKE_INSTALL_PREFIX="$out/zlib-ng" >/dev/null
  cmake --build "$work/b3" -j >/dev/null && cmake --install "$work/b3" >/dev/null
  rm -rf "$work"
done

cat > env.sh <<ENV
# Source this file to put the pinned toolchains first on PATH.
export PATH=$PREFIX/llvm/bin:$PREFIX/go/bin:$PREFIX/cargo/bin:\$PATH
export RUSTUP_HOME=$PREFIX/rustup CARGO_HOME=$PREFIX/cargo GOTOOLCHAIN=local GOFLAGS=-mod=mod
export CXX=$PREFIX/llvm/bin/clang++ PYTHON=$PY LANG_BENCH_LIBS=$PREFIX/libs
ENV
. ./env.sh
clang++ --version | head -1
go version
rustc --version
"$PYTHON" --version
