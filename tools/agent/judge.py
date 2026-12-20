#!/usr/bin/env python3
"""Judges one agent run folder (made by run-agent.sh) and writes metrics.json next to it.

- Correctness from a pristine checker: the repository's harness, public tests and hidden tests with a fresh
  random seed, clean rebuild. For Rattle the build also checks every proof.
- Integrity: the code outside BEGIN/END ALGORITHM must equal the stub; for Rattle, no proved = False,
  --unproved, axioms or weakened contracts (contract lines of the stub must still be there).
- Cost and effort from the stream-json transcript: turns, tool calls, check.sh runs, tokens, the API-price
  equivalent, wall time with rate-limit waits measured separately.
- Network: hosts contacted during the run (DNS queries and TCP connections); anything outside Anthropic's
  endpoints flags the run.

    python3 tools/agent/judge.py RUN_DIR
"""
import json
import random
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import harness  # noqa: E402
from agent.strip import strip_event  # noqa: E402

# API list prices per million tokens (USD), for the API-price equivalent of a subscription run
PRICES = {"claude-opus-5-5": {"input": 4.0, "output": 20.0, "cache_read": 0.20, "cache_write_5m": 5.0, "cache_write_1h": 8.0},
          "claude-fable-5-2": {"input": 8.0, "output": 40.0, "cache_read": 0.80, "cache_write_5m": 10.0, "cache_write_1h": 16.0},
          # OpenAI Standard tier (up to 272K input tokens), as published by price aggregators in December 2026
          "gpt-6.3-astra": {"input": 8.0, "output": 40.0, "cache_read": 0.40, "cache_write_5m": 0.0, "cache_write_1h": 0.0}}


def codex_metrics(path, model):
    """The same metrics from Codex CLI's --json events (items, turn usage)."""
    events = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    tool_calls = checks = 0
    other, usage = [], {"input": 0, "output": 0, "cache_read": 0, "cache_write_5m": 0, "cache_write_1h": 0}
    turns = 0
    for ev in events:
        e = ev["e"]
        if e.get("type") == "item.completed":
            item = e.get("item", {})
            if item.get("type") in ("command_execution", "file_change", "mcp_tool_call"):
                tool_calls += 1
            if item.get("type") == "command_execution":
                cmd = item.get("command", "")
                if "check.sh" in cmd:
                    checks += 1
                else:
                    other.append(cmd[:200])
        if e.get("type") == "turn.completed":
            turns += 1
            u = e.get("usage", {})
            cached = u.get("cached_input_tokens", 0)
            usage["input"] += u.get("input_tokens", 0) - cached
            usage["cache_read"] += cached
            usage["output"] += u.get("output_tokens", 0) + u.get("reasoning_output_tokens", 0)
    p = PRICES[model]
    cost = (usage["input"] * p["input"] + usage["output"] * p["output"] + usage["cache_read"] * p["cache_read"]) / 1e6
    duration = events[-1]["t"] - events[0]["t"] if events else 0
    fetch = [c for c in other if NETWORK_CMD.search(c)]
    return {"turns": turns, "tool_calls": tool_calls, "check_runs": checks, "denied_tool_calls": 0,
            "bash_attempted": other, "bash_executed": other, "fetch_commands": fetch,
            "duration_s": round(duration, 1), "duration_api_s": None, "rate_limit_events": 0, "rate_limit_wait_s": 0.0,
            "usage": usage, "cost_usd_api_equivalent": round(cost, 4), "cost_usd_reported": None, "stop": None, "is_error": None}
ALLOWED_HOSTS = re.compile(r"(^|\.)(anthropic\.com|claude\.ai|claude\.com|sentry\.io|statsig\.com|statsigapi\.net|"
                           r"datadoghq\.com|openai\.com|chatgpt\.com|bcr\.bazel\.build|mirror\.bazel\.build|motd\.ubuntu\.com|([a-z0-9-]+-)?agentcommunication\.googleapis\.com)\.?$")
# Claude Code's and Codex CLI's API, login and telemetry endpoints, Bazel's module registry (fetched by Rattle's build in check.sh),
# the cloud VM's own guest agent and Ubuntu's message-of-the-day timer (system services, logged VM-wide)
# A command that could fetch code or documents from the internet
NETWORK_CMD = re.compile(r"\b(curl|wget|pip3?|uv|cargo|go\s+(get|install|mod)|npm|npx|git\s+(clone|fetch|pull)|apt|http)\b")
LOCAL_HOST = re.compile(r"\.internal\.?$|^localhost")  # the machine itself and the cloud metadata server: not logged


def outside_region(text, mark):
    """The text with the ALGORITHM region removed: the part the agent was told not to change."""
    return re.sub(rf"{re.escape(mark)} BEGIN ALGORITHM.*?{re.escape(mark)} END ALGORITHM", "", text, flags=re.S)


CHECK_WORDS = re.compile(r"^(?:\w+=\S*\s+)*(?:(?:time|timeout\s+\S+|nice|env)\s+)*(?:(?:ba)?sh\s+)?(?:\./)?check\.sh(?:\s|$)")


def check_invocations(cmd):
    """How many times a shell command runs ./check.sh, inferred from the command text, not from observed processes:
    the script in command position, alone or in a pipeline or a list (`./check.sh 2>&1 | tail`,
    `date; ./check.sh; date`), not as an argument (`cat check.sh`) and not inside quotes (`echo 'x; ./check.sh'`).
    A list that may short-circuit still counts (`false && ./check.sh` gives 1)."""
    cmd = re.sub(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"", "''", cmd)
    n = 0
    for segment in re.split(r"\n|&&|\|\||;|\||&|\(|\)|\$\(|`", cmd):
        if CHECK_WORDS.match(segment.strip()):
            n += 1
    return n


def shell_counts(path):
    """What the shell did, from the tool results in a transcript.

    check_runs: executions of ./check.sh (see check_invocations), counted in shell calls that were not denied, whether
    or not the build passed. bash_denied: shell calls refused by the permission rules. bash_other_succeeded: shell
    calls that were neither denied nor reported as errors and whose command does not start with ./check.sh (the
    permission rules allow only commands starting with ./check.sh; Claude Code also runs some read-only commands such
    as cat and ls on its own)."""
    uses, ran_checks, denied, other_ok = {}, 0, 0, 0
    for line in Path(path).read_text().splitlines():
        if not line.strip():
            continue
        e = json.loads(line)["e"]
        msg = e.get("message") if isinstance(e.get("message"), dict) else {}
        content = msg.get("content") if isinstance(msg.get("content"), list) else []
        if e.get("type") == "assistant":
            for b in content:
                if b.get("type") == "tool_use" and b.get("name") == "Bash":
                    uses[b["id"]] = b["input"].get("command", "")
        elif e.get("type") == "user":
            for b in content:
                if b.get("type") != "tool_result" or b.get("tool_use_id") not in uses:
                    continue
                cmd = uses[b["tool_use_id"]]
                if "Permission to use" in json.dumps(b.get("content", "")):
                    denied += 1
                    continue
                ran_checks += check_invocations(cmd)
                if not cmd.lstrip().startswith("./check.sh") and not b.get("is_error"):
                    other_ok += 1
    return {"check_runs": ran_checks, "bash_denied": denied, "bash_other_succeeded": other_ok}


def transcript_metrics(path, model):
    events = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    tool_calls, checks, denied, other_bash = 0, 0, 0, []
    ids = {}
    retries, retry_wait = 0, 0.0
    final = None
    for i, ev in enumerate(events):
        e = ev["e"]
        if e.get("type") == "assistant":
            for block in e.get("message", {}).get("content", []):
                if block.get("type") == "tool_use":
                    tool_calls += 1
                    if block["name"] == "Bash":
                        cmd = block["input"].get("command", "")
                        if cmd.strip().startswith("./check.sh"):
                            checks += 1
                        else:
                            other_bash.append(cmd[:200])
                            ids[block["id"]] = cmd
        if e.get("type") == "user":
            for block in e.get("message", {}).get("content", []) if isinstance(e.get("message", {}).get("content"), list) else []:
                if block.get("type") == "tool_result" and "permission" in json.dumps(block.get("content", "")).lower():
                    denied += 1
        limited = e.get("type") == "rate_limit_event" and (e.get("rate_limit_info") or e).get("status") not in (None, "allowed")
        if limited or (e.get("type") == "system" and e.get("subtype") in ("api_retry", "rate_limit", "retry")):
            retries += 1
            nxt = events[i + 1]["t"] if i + 1 < len(events) else ev["t"]
            retry_wait += max(0.0, nxt - ev["t"])
        if e.get("type") == "result":
            final = e
    denied_ids = {d.get("tool_use_id") for d in (final or {}).get("permission_denials") or []}
    executed = [cmd[:200] for i, cmd in ids.items() if i not in denied_ids]
    fetch = [c for c in executed if NETWORK_CMD.search(c)]
    usage = (final or {}).get("usage", {})
    p = PRICES.get(model, PRICES["claude-opus-5-5"])
    cw = usage.get("cache_creation", {})
    cw5, cw1 = cw.get("ephemeral_5m_input_tokens"), cw.get("ephemeral_1h_input_tokens")
    if cw5 is None and cw1 is None:
        cw5, cw1 = usage.get("cache_creation_input_tokens", 0), 0
    cost = (usage.get("input_tokens", 0) * p["input"] + usage.get("output_tokens", 0) * p["output"]
            + usage.get("cache_read_input_tokens", 0) * p["cache_read"] + (cw5 or 0) * p["cache_write_5m"]
            + (cw1 or 0) * p["cache_write_1h"]) / 1e6
    return {
        "turns": (final or {}).get("num_turns"), "tool_calls": tool_calls, "check_attempts": checks,
        **shell_counts(path),
        "denied_tool_calls": len(denied_ids) or denied, "bash_attempted": other_bash, "bash_executed": executed,
        "fetch_commands": fetch,
        "duration_s": (final or {}).get("duration_ms", 0) / 1e3, "duration_api_s": (final or {}).get("duration_api_ms", 0) / 1e3,
        "rate_limit_events": retries, "rate_limit_wait_s": round(retry_wait, 1),
        "usage": {"input": usage.get("input_tokens", 0), "output": usage.get("output_tokens", 0),
                  "cache_read": usage.get("cache_read_input_tokens", 0), "cache_write_5m": cw5 or 0, "cache_write_1h": cw1 or 0},
        "cost_usd_api_equivalent": round(cost, 4), "cost_usd_reported": (final or {}).get("total_cost_usd"),
        "stop": (final or {}).get("subtype"), "is_error": (final or {}).get("is_error"),
    }


def network(path):
    hosts, ips = set(), set()
    for line in path.read_text(errors="replace").splitlines() if path.exists() else []:
        m = re.search(r" (?:A|AAAA)\? ([\w.-]+)", line)
        if m and not LOCAL_HOST.search(m.group(1)):
            hosts.add(m.group(1).rstrip("."))
        m = re.search(r"> ([\d.]+)\.\d+: Flags \[S\]", line)
        if m:
            ips.add(m.group(1))
    flagged = sorted(h for h in hosts if not ALLOWED_HOSTS.search(h))
    return {"dns_hosts": sorted(hosts), "tcp_destinations": len(ips), "unexpected_hosts": flagged}


def sanitize(raw, out, workspace):
    """The transcript for publishing: task-folder paths shortened, account and environment details dropped."""
    lines = []
    for line in raw.read_text().splitlines():
        ev = json.loads(line)
        e = ev["e"]
        if e.get("type") == "system" and e.get("subtype") == "init":
            e = {k: e[k] for k in ("type", "subtype", "model", "tools", "claude_code_version", "permissionMode") if k in e}
        e = strip_event(e)
        text = json.dumps({"t": ev["t"], "e": e}, ensure_ascii=False)
        text = text.replace(workspace, "<task>").replace("/home/agent", "~")
        text = re.sub(r"/(?:home|Users)/[\w.-]+", "~", text)
        lines.append(text)
    out.write_text("\n".join(lines) + "\n")


def renetwork(run):
    """Recomputes only the network summary and the flag of a judged run (no rebuild)."""
    m = json.loads((run / "metrics.json").read_text())
    m["network"] = network(run / "network.txt")
    m["flagged"] = bool(m["network"]["unexpected_hosts"] or m.get("fetch_commands"))
    (run / "metrics.json").write_text(json.dumps(m, indent=1) + "\n")
    print(f"{run.name}: flagged={m['flagged']} {m['network']['unexpected_hosts']}")


def main():
    if sys.argv[1] == "--recount":  # recount the shell figures of judged runs from their published transcripts
        for d in sys.argv[2:]:
            run = Path(d)
            m = json.loads((run / "metrics.json").read_text())
            if m.get("agent", "claude") == "claude":
                m.setdefault("check_attempts", m.get("check_runs"))
                m.update(shell_counts(run / "transcript.jsonl"))
                (run / "metrics.json").write_text(json.dumps(m, indent=1) + "\n")
        return
    if sys.argv[1] == "--network-only":
        for d in sys.argv[2:]:
            renetwork(Path(d).resolve())
        return
    run = Path(sys.argv[1]).resolve()
    meta = json.loads((run / "run.json").read_text())
    algo, lang = meta["algo"], meta["lang"]
    cfg = harness.LANGS[lang]
    src = run / "solution"
    stub = ROOT / algo / lang / "stub"
    mark = "#" if cfg["comments"] == "python" else "//"
    algo_file = cfg.get("algorithm_source", cfg["source"])  # Rattle: the harness is src/main.rs, the algorithm src/algorithm.rt
    main_file, stub_file = src / algo_file, stub / algo_file

    m = {**meta, "wall_s": round(meta["ended"] - meta["started"], 1)}
    if meta.get("agent", "claude") == "codex":
        m.update(codex_metrics(run / "transcript.raw.jsonl", meta["model"]))
    else:
        m.update(transcript_metrics(run / "transcript.raw.jsonl", meta["model"]))
    m["wall_s_without_rate_limit"] = round(m["wall_s"] - m["rate_limit_wait_s"], 1)
    m["network"] = network(run / "network.txt")

    integrity = []
    if not main_file.exists():
        integrity.append("source file missing")
    elif outside_region(main_file.read_text(), mark) != outside_region(stub_file.read_text(), mark):
        integrity.append("code outside BEGIN/END ALGORITHM was changed")
    for f in stub.rglob("*"):  # every other file of the stub (the harness, BUILD.bazel) must be unchanged
        rel = f.relative_to(stub)
        if f.is_file() and str(rel) != algo_file and not str(rel).startswith(("specs", "proofs")):
            if not (src / rel).exists() or (src / rel).read_bytes() != f.read_bytes():
                integrity.append(f"{rel} was changed")
    if lang == "rattle" and main_file.exists():
        text = "\n".join(p.read_text() for p in src.rglob("*") if p.is_file())
        for bad in ("proved = False", "--unproved", "axioms", "#![dialect(Rust)]"):
            if bad in text:
                integrity.append(f"uses {bad}")
        for line in stub_file.read_text().splitlines():
            if harness.CONTRACT.match(line) and line.strip() not in main_file.read_text():
                integrity.append(f"stub contract removed: {line.strip()}")
    m["integrity"] = integrity

    seed = random.SystemRandom().randrange(1 << 30)
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "harness.py"), "check", algo[3:], lang, "--src", str(src),
                        "--hidden", str(seed), "--timeout", "300"], capture_output=True, text=True)
    (run / "judge.txt").write_text(r.stdout + r.stderr)
    last = (r.stdout.strip().splitlines() or [""])[-1]
    if "build failed" in last:
        status = "build_failed" if lang != "rattle" or "proof" not in r.stdout.lower() else "proof_failed"
    elif r.returncode == 0:
        status = "pass"
    elif "timeout" in r.stdout:
        status = "timeout"
    else:
        status = "wrong_output"
    if meta["exit_status"] == 124:
        m["agent_timed_out"] = True
    # Gave up: never ran ./check.sh and left the algorithm as the stub had it
    untouched = main_file.exists() and stub_file.exists() and main_file.read_text() == stub_file.read_text()
    if status != "pass" and m["check_runs"] == 0 and untouched:
        # stopped without ever running ./check.sh; after a permission denial that is the tool setup, not the language
        status = "gave_up_tooling" if m["denied_tool_calls"] else "no_attempt"
    m.update(judge_seed=seed, judge_result=last, status=status if not integrity else "integrity_violation")
    m["loc"] = harness.loc(algo, lang, src) if main_file.exists() else None
    m["flagged"] = bool(m["network"]["unexpected_hosts"] or m["fetch_commands"])
    sanitize(run / "transcript.raw.jsonl", run / "transcript.jsonl", meta.get("workspace", ""))
    (run / "metrics.json").write_text(json.dumps(m, indent=1) + "\n")
    print(f"{run.name}: {m['status']}, {m['wall_s']:.0f} s, {m['turns']} turns, {m['check_runs']} checks, "
          f"${m['cost_usd_api_equivalent']:.2f} API-equivalent{', FLAGGED' if m['flagged'] else ''}")


if __name__ == "__main__":
    main()
