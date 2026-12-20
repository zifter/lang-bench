#!/usr/bin/env bash
# Builds one Rattle crate (a folder with BUILD.bazel, src/, specs/, proofs/) as an O3 binary, with every proof
# checked, and copies the binary to OUT. The crate's BUILD.bazel defines rattle_binary(name = "main", ...).
#   tools/rattle-build.sh CRATE_DIR OUT
# RATTLE_HOME: the Rattle checkout built by tools/install-rattle.sh. RATTLE_WORK: the Bazel module used for builds
# (default ~/.cache/rattle-work); keeping it between builds keeps Bazel's cache of the standard library's proofs.
set -euo pipefail
src=$(cd "$1" && pwd)
out=$2
: "${RATTLE_HOME:?set RATTLE_HOME to the Rattle checkout (tools/install-rattle.sh)}"
work=${RATTLE_WORK:-$HOME/.cache/rattle-work}
mkdir -p "$work"
cat > "$work/MODULE.bazel" <<MODULE
bazel_dep(name = "rattle")
local_path_override(module_name = "rattle", path = "$RATTLE_HOME/rattle")
MODULE
cp "$RATTLE_HOME/rattle/.bazelversion" "$work/.bazelversion"
touch "$work/BUILD.bazel"
rm -rf "$work/crate"
cp -R "$src" "$work/crate"
cd "$work"
bazel build --color=no --curses=no --show_result=0 //crate:main
rm -f "$out"
cp -L bazel-bin/crate/main "$out"
chmod u+w "$out"
