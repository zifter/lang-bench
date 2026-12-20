#!/usr/bin/env bash
# All agent runs: REPEATS rounds; in each round every (algorithm, language) once, algorithms in order, languages
# shuffled per algorithm. Skips runs that already exist (by repeat number).
#   ./run-agent-all.sh [REPEATS] [LANGS]      e.g. ./run-agent-all.sh 3 "cpp rust go python"
set -uo pipefail
cd "$(dirname "$0")"
REPEATS=${1:-3}
LANGS=${2:-"cpp rust go python rattle"}
for rep in $(seq 1 "$REPEATS"); do
  for d in 0*-*/; do
    algo=${d#*-}; algo=${algo%/}
    for lang in $(printf '%s\n' $LANGS | shuf --random-source=<(yes "$rep$algo")); do
      if ls "$d$lang/agent-runs/"*-r"$rep"/metrics.json >/dev/null 2>&1; then continue; fi
      # do not run while something else loads the machine (it would skew build and check times)
      while awk -v max="${MAX_LOAD:-4}" '{exit !($1 > max)}' /proc/loadavg; do sleep 60; done
      ./run-agent.sh "$algo" "$lang" "$rep" || echo "run failed: $algo $lang $rep"
    done
  done
done
