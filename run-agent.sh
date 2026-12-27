#!/usr/bin/env bash
# One agent run: Claude Code writes ALGO in LANG from the stub, in a fresh task folder, then the judge checks it.
#   ./run-agent.sh ALGO LANG [REPEAT]        e.g. ./run-agent.sh base64 rust 1
# Runs Claude Code as the unprivileged user $AGENT_USER (default: agent), who must be logged in to Claude Code.
# Needs sudo for tcpdump (the network log) and to run as $AGENT_USER. Settings: AGENT_MODEL, AGENT_EFFORT, AGENT_TIMEOUT_MIN.
set -euo pipefail
cd "$(dirname "$0")"
ALGO=$1 LANG_=$2 REP=${3:-1}
AGENT_CLI=${AGENT_CLI:-claude}     # claude (Claude Code) or codex (Codex CLI): a separate, labelled series
MODEL=${AGENT_MODEL:-$([ "$AGENT_CLI" = codex ] && echo gpt-6.3-astra || echo claude-opus-5-5)}
EFFORT=${AGENT_EFFORT:-$([ "$AGENT_CLI" = codex ] && echo high || echo medium)}
AGENT_USER=${AGENT_USER:-agent}
TIMEOUT_MIN=${AGENT_TIMEOUT_MIN:-$([ "$LANG_" = rattle ] && echo 240 || echo 90)}
ENV_FILE=${LANG_BENCH_ENV:-/opt/lang-bench/env.sh}
. "$ENV_FILE"
algo_dir=$(ls -d 0?-"$ALGO")
run_id=$(date -u +%Y%m%dT%H%M%SZ)-r$REP
[ "$AGENT_CLI" = claude ] || run_id=$run_id-$AGENT_CLI
# another model or effort is a separate series: its run folders carry the model name
[ "$AGENT_CLI" != claude ] || [ "$MODEL-$EFFORT" = claude-opus-5-5-medium ] || run_id=$run_id-${MODEL#claude-}-$EFFORT
out=$PWD/$algo_dir/$LANG_/agent-runs/$run_id
ws=/home/$AGENT_USER/runs/$ALGO-$LANG_-$run_id
mkdir -p "$out"

"$PYTHON" tools/agent/workspace.py "$ALGO" "$LANG_" "/tmp/ws-$run_id"
sudo mv "/tmp/ws-$run_id" "$ws"
sudo chown -R "$AGENT_USER:$AGENT_USER" "$ws"

# Every outgoing TCP connection (SYN) and DNS query during the run
sudo tcpdump -i any -nn -l -tttt '(tcp[tcpflags] & tcp-syn != 0 and tcp[tcpflags] & tcp-ack == 0) or (udp port 53)' \
  > "$out/network.txt" 2>/dev/null &
tcpdump_pid=$!
sleep 1

# Tools: read and edit files only inside the task folder, run only ./check.sh. For Rattle and Blood also read its checkout
# (library sources and specs: the documentation of a language the model may not know).
tools=("Read(./**)" "Edit(./**)" "Write(./**)" Glob Grep "Bash(./check.sh)" "Bash(./check.sh *)")
[ "$LANG_" = rattle ] && tools+=("Read(${RATTLE_HOME:?}/**)")
[ "$LANG_" = blood ] && tools+=("Read(${LANG_BENCH_BLOOD:?}/src/**)")
printf -v tools_q "'%s' " "${tools[@]}"

if [ "$AGENT_CLI" = codex ]; then
  claude_version=$(sudo -u "$AGENT_USER" -H bash -lc '~/.local/bin/codex --version' | head -1)
else
  claude_version=$(sudo -u "$AGENT_USER" -H bash -lc 'claude --version' | head -1)
fi
load_before=$(cut -d' ' -f1 /proc/loadavg)
started=$(date +%s.%N)
set +e
sudo -u "$AGENT_USER" -H env -i HOME=/home/$AGENT_USER PATH="$PATH:/home/$AGENT_USER/.local/bin" TERM=dumb \
  RUSTUP_HOME="$RUSTUP_HOME" CARGO_HOME="$CARGO_HOME" GOTOOLCHAIN=local CXX="$CXX" PYTHON="$PYTHON" \
  PYTHON_HARNESS="$PYTHON" RATTLE_HOME="${RATTLE_HOME:-}" LANG_BENCH_BLOOD="${LANG_BENCH_BLOOD:-}" DISABLE_AUTOUPDATER=1 \
  bash -c "cd '$ws' && if [ '$AGENT_CLI' = codex ]; then
    # Codex has no per-command allowlist: its sandbox lets it write only inside the task folder and the build
    # cache; network inside the sandbox is on (Bazel's server needs loopback), and the VM-wide log records it.
    timeout ${TIMEOUT_MIN}m ~/.local/bin/codex exec 'Read PROMPT.md and do the task it describes.' \
      --json -m '$MODEL' -c model_reasoning_effort='$EFFORT' -c web_search=disabled -c tools.web_search=false -c check_for_update_on_startup=false \
      -c sandbox_mode=workspace-write -c sandbox_workspace_write.network_access=true \
      -c 'sandbox_workspace_write.writable_roots=[\"/home/$AGENT_USER/.cache\"]' \
      --skip-git-repo-check --ephemeral --ignore-user-config < /dev/null
  else timeout ${TIMEOUT_MIN}m claude -p 'Read PROMPT.md and do the task it describes.' \
    --model '$MODEL' --effort '$EFFORT' --output-format stream-json --verbose --no-session-persistence \
    --setting-sources '' --strict-mcp-config --permission-mode dontAsk \
    --allowedTools $tools_q --disallowedTools WebSearch WebFetch Agent Task < /dev/null; fi" \
  | "$PYTHON" tools/agent/stamp.py > "$out/transcript.raw.jsonl"
status=${PIPESTATUS[0]}
set -e
ended=$(date +%s.%N)
load_after=$(cut -d' ' -f1 /proc/loadavg)
sleep 1
sudo kill "$tcpdump_pid" 2>/dev/null || true

cat > "$out/run.json" <<JSON
{"run_id": "$run_id", "algo": "$algo_dir", "lang": "$LANG_", "repeat": $REP, "agent": "$AGENT_CLI", "model": "$MODEL", "effort": "$EFFORT",
 "claude_code": "$claude_version", "workspace": "$ws", "allowed_tools": "$(printf '%s ' "${tools[@]}" | sed 's/"/\\"/g')", "timeout_min": $TIMEOUT_MIN, "exit_status": $status, "load_avg": [$load_before, $load_after],
 "started": $started, "ended": $ended}
JSON
sudo cp -r "$ws/solution" "$out/solution"
sudo rm -rf "$ws"   # no later run can read this one
sudo chown -R "$(id -u):$(id -g)" "$out"
"$PYTHON" tools/agent/judge.py "$out"
