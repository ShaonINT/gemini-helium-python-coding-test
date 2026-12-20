#!/usr/bin/env python3
"""Benchmark harness: run every task x arm x rep in a fresh copy of the repo.

Usage:
  python3 bench/run.py                      # all arms, all tasks, 2 reps, arms in parallel
  python3 bench/run.py --arms helium --tasks t1_wape_zero --reps 1

Each run:
  1. resets bench/retail_forecast to the baseline commit (git reset --hard && git clean -fd)
  2. copies it to runs/<arm>/<task>/r<rep>/
  3. sends the task prompt to the arm's CLI in non-interactive mode, cwd = run folder
  4. saves transcript, final summary, git diff -U0, token/cost stats, wall time,
     and an independent pytest run (junit xml) to results/raw/
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "bench"
REPO = BENCH / "retail_forecast"
RUNS = ROOT / "runs"
RAW = ROOT / "results" / "raw"
AGY = str(Path.home() / ".gemini" / "bin" / "agy")
EMPTY_MCP = BENCH / "empty_mcp.json"
# OpenAI's Codex CLI as bundled with the ChatGPT desktop app (signed in with the user's ChatGPT account)
CODEX = "/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex"
TIMEOUT_S = 900

TASKS = json.loads((BENCH / "tasks" / "tasks.json").read_text())
BASELINE = TASKS["baseline_commit"]

ARMS = {
    # Google models in Google's own agent CLI (Antigravity CLI), default thinking level
    "helium": {"cli": "agy", "model": "gemini-helium", "label": "Gemini Helium (Antigravity CLI)"},
    "hydrogen": {"cli": "agy", "model": "gemini-4-hydrogen", "label": "Gemini 4 Hydrogen (Antigravity CLI)"},
    # Same Claude model in both harnesses: separates model effect from harness effect
    "sonnet_cc": {"cli": "claude", "model": "claude-sonnet-5-5", "label": "Claude Sonnet 5.5 (Claude Code)"},
    "sonnet_agy": {"cli": "agy", "model": "claude-sonnet-5-5", "label": "Claude Sonnet 5.5 (Antigravity CLI)"},
    # OpenAI's mid-tier ("fast, go-to model for coding") in OpenAI's own agent CLI, its default reasoning level (low)
    "gpt_sol": {"cli": "codex", "model": "gpt-6.2-sol", "label": "GPT-6.2 Sol (Codex CLI)"},
}

ENV = dict(os.environ, COPYFILE_DISABLE="1", PYTHONDONTWRITEBYTECODE="1", GIT_OPTIONAL_LOCKS="0")
_repo_lock = threading.Lock()


def sh(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=str(cwd), env=ENV, capture_output=True, text=True, **kw)


def fresh_copy(dest):
    """Reset the bench repo to baseline and copy it to dest."""
    with _repo_lock:
        sh(["git", "reset", "--hard", BASELINE], REPO)
        sh(["git", "clean", "-fd"], REPO)
        if dest.exists():
            shutil.rmtree(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        # copyfile (not copy2) so no extended attributes are copied: on exFAT those
        # become ._* AppleDouble files, which break git's pack index (non-monotonic index)
        shutil.copytree(REPO, dest, copy_function=shutil.copyfile,
                        ignore=shutil.ignore_patterns("._*", "__pycache__", ".pytest_cache", ".DS_Store"))
    strip_appledouble(dest)
    sh(["git", "reset", "--hard", BASELINE], dest)
    sh(["git", "clean", "-fd"], dest)
    strip_appledouble(dest)
    head = sh(["git", "rev-parse", "HEAD"], dest).stdout.strip()
    assert head == BASELINE, head
    stray = [str(p) for p in dest.rglob("._*")]
    assert not stray, stray[:5]
    status = sh(["git", "status", "--porcelain"], dest)
    assert status.stdout.strip() == "" and "warning" not in status.stderr.lower(), (status.stdout, status.stderr)


def strip_appledouble(folder):
    for p in sorted(folder.rglob("._*"), reverse=True):
        if p.is_file():
            p.unlink()


def build_cmd(arm, prompt):
    a = ARMS[arm]
    if a["cli"] == "codex":
        # no user config, rules, plugins or saved session; edits limited to the run folder; no approval prompts
        return [CODEX, "exec", prompt, "--ignore-user-config", "--ignore-rules", "--ephemeral", "--skip-git-repo-check",
                "--json", "-s", "workspace-write", "-c", 'approval_policy="never"', "-m", a["model"]]
    if a["cli"] == "agy":
        return [AGY, "-p", prompt, "--model", a["model"], "--output-format", "stream-json",
                "--dangerously-skip-permissions", "--print-timeout", "%ds" % TIMEOUT_S]
    return ["claude", "-p", prompt, "--model", a["model"], "--output-format", "stream-json", "--verbose",
            "--permission-mode", "acceptEdits",
            "--allowedTools", "Bash(python3 -m pytest:*)", "Bash(pytest:*)", "Bash(python -m pytest:*)",
            "--setting-sources", "project", "--disable-slash-commands",
            "--strict-mcp-config", "--mcp-config", str(EMPTY_MCP), "--no-session-persistence"]


def parse_agy(lines):
    events, final, usage, status = [], "", {"input": 0, "output": 0, "thinking": 0, "cache_read": 0}, None
    step_text, final_full = {}, ""
    for line in lines:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("event") == "step_update":
            su = d["step_update"]
            if su.get("state") == "DONE" and su.get("step_type") == "tool":
                ti = su.get("tool_info", {})
                events.append({"type": "tool", "name": su.get("tool_name"), "input": ti.get("parameters", {}),
                               "output": ti.get("output", "")})
            if su.get("state") == "DONE" and su.get("step_type") == "agent_response" and su.get("usage"):
                u = su["usage"]
                usage["input"] += u.get("input_tokens", 0)
                usage["output"] += u.get("output_tokens", 0)
                usage["thinking"] += u.get("thinking_tokens", 0)
                usage["cache_read"] += u.get("cache_read_tokens", 0)
        elif d.get("event") == "result":
            r = d["result"]
            final_full = r.get("response", "") or ""
            status = r.get("status")
        if d.get("event") == "step_update" and d["step_update"].get("step_type") == "agent_response":
            su = d["step_update"]
            step_text[su["step_index"]] = step_text.get(su["step_index"], "") + (su.get("text_delta") or "")
    # final summary = the last agent message only (Claude Code's `result` is also only its last message)
    texts = [step_text[k] for k in sorted(step_text) if step_text[k].strip()]
    final = texts[-1] if texts else final_full
    return {"events": events, "final": final, "final_full": final_full, "usage": usage, "status": status, "cost_usd_reported": None}


def parse_codex(lines):
    events, msgs, usage, status, raw_usage = [], [], {"input": 0, "output": 0, "thinking": 0, "cache_read": 0}, None, []
    for line in lines:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        t = d.get("type")
        if t == "item.completed":
            it = d.get("item", {})
            k = it.get("type")
            if k == "command_execution":
                events.append({"type": "tool", "name": "exec", "input": {"command": it.get("command", "")},
                               "output": it.get("aggregated_output", ""), "exit_code": it.get("exit_code")})
            elif k == "file_change":
                events.append({"type": "tool", "name": "apply_patch", "input": {"changes": it.get("changes")}, "output": it.get("status", "")})
            elif k == "agent_message":
                msgs.append((it.get("phase"), it.get("text", "")))
            elif k not in ("tool_call", "reasoning"):
                events.append({"type": "tool", "name": k, "input": {kk: vv for kk, vv in it.items() if kk not in ("id", "type")}, "output": ""})
        elif t == "turn.completed":
            u = d.get("usage", {})
            raw_usage.append(u)
            cached = u.get("cached_input_tokens", 0)
            reason = u.get("reasoning_output_tokens", 0)
            usage["input"] += u.get("input_tokens", 0) - cached          # OpenAI's input count includes cached tokens
            usage["cache_read"] += cached
            usage["thinking"] += reason
            usage["output"] += u.get("output_tokens", 0) - reason        # and its output count includes reasoning
            status = status or "success"
        elif t in ("turn.failed", "error"):
            status = "error: " + json.dumps(d)[:200]
    finals = [m for ph, m in msgs if ph == "final_answer" and m.strip()]
    final = finals[-1] if finals else (msgs[-1][1] if msgs else "")
    full = "\n\n".join(m for _, m in msgs)
    return {"events": events, "final": final, "final_full": full, "usage": usage, "status": status,
            "cost_usd_reported": None, "raw_usage": raw_usage}


def parse_claude(lines):
    events, final, usage, status, cost, denials = [], "", {"input": 0, "output": 0, "thinking": 0, "cache_read": 0}, None, None, []
    pending = {}
    for line in lines:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") == "assistant":
            for c in d["message"].get("content", []):
                if c.get("type") == "tool_use":
                    pending[c["id"]] = {"type": "tool", "name": c["name"], "input": c.get("input", {}), "output": ""}
                    events.append(pending[c["id"]])
        elif d.get("type") == "user":
            content = d.get("message", {}).get("content", [])
            if isinstance(content, list):
                for c in content:
                    if isinstance(c, dict) and c.get("type") == "tool_result" and c.get("tool_use_id") in pending:
                        out = c.get("content")
                        if not isinstance(out, str):
                            out = "\n".join(x.get("text", "") for x in out if isinstance(x, dict)) if isinstance(out, list) else json.dumps(out)
                        pending[c["tool_use_id"]]["output"] = out
                        pending[c["tool_use_id"]]["is_error"] = c.get("is_error")
        elif d.get("type") == "result":
            final = d.get("result", "") or ""
            status = d.get("subtype")
            cost = d.get("total_cost_usd")
            denials = d.get("permission_denials", [])
            for m in (d.get("modelUsage") or {}).values():
                usage["input"] += m.get("inputTokens", 0) + m.get("cacheCreationInputTokens", 0)
                usage["output"] += m.get("outputTokens", 0)
                usage["thinking"] += m.get("thinkingTokens", 0) or 0
                usage["cache_read"] += m.get("cacheReadInputTokens", 0)
    return {"events": events, "final": final, "usage": usage, "status": status, "cost_usd_reported": cost,
            "permission_denials": denials}


def pytest_after(run_dir, tag):
    junit = RAW / (tag + ".junit.xml")
    p = sh([sys.executable, "-m", "pytest", "-q", "--tb=no", "-p", "no:cacheprovider", "--junitxml", str(junit)],
           run_dir, timeout=300)
    return {"exit": p.returncode, "tail": p.stdout.strip().splitlines()[-1:] if p.stdout else []}


def run_one(arm, task, rep):
    tag = "%s__%s__r%d" % (arm, task["id"], rep)
    meta_path = RAW / (tag + ".meta.json")
    if meta_path.exists():
        print("skip (done) " + tag, flush=True)
        return
    run_dir = RUNS / arm / task["id"] / ("r%d" % rep)
    fresh_copy(run_dir)
    cmd = build_cmd(arm, task["prompt"])
    started = datetime.now(timezone.utc).isoformat()
    t0 = time.monotonic()
    error = None
    try:
        p = subprocess.run(cmd, cwd=str(run_dir), env=ENV, capture_output=True, text=True, timeout=TIMEOUT_S + 60,
                           stdin=subprocess.DEVNULL)
        stdout, stderr, rc = p.stdout, p.stderr, p.returncode
    except subprocess.TimeoutExpired as e:
        stdout = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        stderr = e.stderr.decode() if isinstance(e.stderr, bytes) else (e.stderr or "")
        rc, error = None, "timeout after %ds" % (TIMEOUT_S + 60)
    wall = time.monotonic() - t0
    (RAW / (tag + ".transcript.jsonl")).write_text(stdout)
    (RAW / (tag + ".stderr.txt")).write_text(stderr)
    parsed = {"agy": parse_agy, "claude": parse_claude, "codex": parse_codex}[ARMS[arm]["cli"]](stdout.splitlines())
    (RAW / (tag + ".final.txt")).write_text(parsed["final"])
    (RAW / (tag + ".final_full.txt")).write_text(parsed.get("final_full") or parsed["final"])
    (RAW / (tag + ".events.json")).write_text(json.dumps(parsed["events"], indent=1))
    # diff: include new untracked files via intent-to-add
    sh(["git", "add", "-A", "-N"], run_dir)
    diff = sh(["git", "diff", "-U0", "--no-color", BASELINE], run_dir).stdout
    (RAW / (tag + ".diff")).write_text(diff)
    numstat = sh(["git", "diff", "--numstat", BASELINE], run_dir).stdout
    tests = pytest_after(run_dir, tag)
    if rc not in (0, None) and error is None:
        error = "exit code %s" % rc
    if parsed["status"] not in ("SUCCESS", "success") and error is None:
        error = "status %s" % parsed["status"]
    meta = {
        "tag": tag, "arm": arm, "arm_label": ARMS[arm]["label"], "model": ARMS[arm]["model"], "cli": ARMS[arm]["cli"],
        "task": task["id"], "rep": rep, "prompt": task["prompt"], "cmd": cmd[:2] + ["<prompt>"] + cmd[3:],
        "started_utc": started, "wall_s": round(wall, 2), "exit_code": rc, "error": error,
        "status": parsed["status"], "usage": parsed["usage"], "cost_usd_reported": parsed["cost_usd_reported"],
        "permission_denials": parsed.get("permission_denials"), "n_tool_calls": len(parsed["events"]),
        "raw_usage": parsed.get("raw_usage"),
        "numstat": numstat, "pytest_after": tests, "run_dir": str(run_dir.relative_to(ROOT)),
    }
    meta_path.write_text(json.dumps(meta, indent=1))
    print("%s  %5.1fs  out=%s  err=%s" % (tag, wall, parsed["usage"]["output"], error), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", default=",".join(ARMS))
    ap.add_argument("--tasks", default="all")
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--serial", action="store_true", help="run arms one after another")
    args = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    arms = args.arms.split(",")
    tasks = TASKS["tasks"] if args.tasks == "all" else [t for t in TASKS["tasks"] if t["id"] in args.tasks.split(",")]

    def arm_worker(arm):
        for rep in range(1, args.reps + 1):
            for t in tasks:
                try:
                    run_one(arm, t, rep)
                except Exception as e:  # a failed run is content: record it
                    (RAW / ("%s__%s__r%d.harness_error.txt" % (arm, t["id"], rep))).write_text(repr(e))
                    print("HARNESS ERROR %s %s r%d: %r" % (arm, t["id"], rep, e), flush=True)

    if args.serial:
        for a in arms:
            arm_worker(a)
    else:
        with ThreadPoolExecutor(len(arms)) as ex:
            list(ex.map(arm_worker, arms))
    with _repo_lock:
        sh(["git", "reset", "--hard", BASELINE], REPO)
        sh(["git", "clean", "-fd"], REPO)


if __name__ == "__main__":
    main()
