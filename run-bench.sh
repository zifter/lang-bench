#!/usr/bin/env bash
# Runs the whole benchmark on this machine: checks every implementation, then times them all.
#   ./run-bench.sh [--label NAME] [--runs N] [--algo A,B] [--impl X,Y]
# Toolchains: source $LANG_BENCH_ENV (default /opt/lang-bench/env.sh, made by tools/install-toolchains.sh).
# Rattle runs only if $RATTLE_HOME points at a built toolchain (tools/install-rattle.sh).
set -euo pipefail
cd "$(dirname "$0")"
ENV_FILE=${LANG_BENCH_ENV:-/opt/lang-bench/env.sh}
[ -f "$ENV_FILE" ] && . "$ENV_FILE"
PY=${PYTHON_HARNESS:-python3}
"$PY" tools/gen_tasks.py --check
for d in 0*-*/; do
  algo=${d#*-}; algo=${algo%/}
  for impl in $("$PY" -c "import sys; sys.argv=['x']; sys.path.insert(0,'tools'); import harness; print(' '.join(harness.impls('$algo')))"); do
    printf '%-14s %-16s ' "$algo" "$impl"
    "$PY" tools/harness.py check "$algo" "$impl" --hidden 1 | tail -1
  done
done | tee /dev/stderr | grep -v "all tests pass" && { echo "some checks failed" >&2; exit 1; }
exec "$PY" tools/harness.py bench "$@"
