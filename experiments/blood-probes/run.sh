#!/usr/bin/env bash
# Small programs that show where the pinned Blood release goes wrong, or that check that it does not. Run it only on a
# throwaway Linux machine. Each case says what is wanted at the top of its main.blood. The "own" cases are ours; the
# others reproduce issues already reported upstream (github.com/anomalyco/blood/issues/<number>).
#   experiments/blood-probes/run.sh > results/blood-probes.txt
set -uo pipefail
cd "$(dirname "$0")/cases"
: "${LANG_BENCH_BLOOD:?}"
export BLOOD_TOOLCHAIN=local BLOOD_OFFLINE=1
[ -z "${CXX:-}" ] || export BLOOD_CC=${BLOOD_CC:-${CXX%++}}
"$LANG_BENCH_BLOOD/blood" --version
for c in */; do
  c=${c%/}
  work=$(mktemp -d)
  cp "$c"/*.blood "$work/"
  export BLOOD_CACHE_DIR=$work-cache
  echo; echo "== $c: $(sed -n '1s|^/// ||p' "$c/main.blood")"
  (
    cd "$work"
    /usr/bin/time -f 'check: exit %x, %e s, %M KB' timeout 300 "$LANG_BENCH_BLOOD/blood" check 2>&1 | tail -15
    if timeout 300 "$LANG_BENCH_BLOOD/blood" build app.main --release --opt 3 -o "$work/out" > "$work/build.txt" 2>&1; then
      for scrub in 0 1; do
        if [ $scrub = 1 ]; then export BLOOD_RT_SCRUB=1; fi
        timeout 60 ./out 2>&1 | head -5
        echo "run (BLOOD_RT_SCRUB=$scrub): exit ${PIPESTATUS[0]}"
      done
    else
      echo "build: failed"; tail -8 "$work/build.txt"
    fi
  ) 2>&1 | sed "s|$work|<work>|g"
  rm -rf "$work" "$work-cache"
done
