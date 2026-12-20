#!/usr/bin/env python3
"""Camera re-run: all 5 contestants start at the same instant on ONE scoped task (t6 parse_week).

Not part of the 80-run benchmark. Uses the same fresh_copy() and build_cmd() as run.py, so isolation and
flags are identical. Every stdout line is stamped with seconds since the shared start, so the video can
replay the four terminals side by side at their real speed.

Output: results/race/<arm>.stream.jsonl ({"t": seconds, "line": raw stream-json line}),
        results/race/<arm>.diff, results/race/race_meta.json
"""
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run  # noqa: E402  (same harness as the benchmark)

TASK_ID = "t6_date_dayfirst"
OUT = run.ROOT / "results" / "race"
OUT.mkdir(parents=True, exist_ok=True)
task = next(t for t in run.TASKS["tasks"] if t["id"] == TASK_ID)
arms = ["helium", "hydrogen", "sonnet_agy", "sonnet_cc", "gpt_sol"]

dirs = {}
for a in arms:
    d = run.RUNS / "_race" / a
    run.fresh_copy(d)
    dirs[a] = d

barrier = threading.Barrier(len(arms))
meta = {"task": TASK_ID, "prompt": task["prompt"], "baseline": run.BASELINE, "arms": {}}
t0_holder = {}


def go(arm):
    cmd = run.build_cmd(arm, task["prompt"])
    out = open(OUT / (arm + ".stream.jsonl"), "w")
    barrier.wait()
    t0_holder.setdefault("t0", time.monotonic())
    t0 = t0_holder["t0"]
    p = subprocess.Popen(cmd, cwd=str(dirs[arm]), env=run.ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, bufsize=1, stdin=subprocess.DEVNULL)
    for line in p.stdout:
        out.write(json.dumps({"t": round(time.monotonic() - t0, 3), "line": line.rstrip("\n")}) + "\n")
        out.flush()
    p.wait(timeout=run.TIMEOUT_S)
    end = round(time.monotonic() - t0, 3)
    out.close()
    (OUT / (arm + ".stderr.txt")).write_text(p.stderr.read())
    diff = run.sh(["git", "diff", "-U0", "--no-color", run.BASELINE], dirs[arm]).stdout
    (OUT / (arm + ".diff")).write_text(diff)
    pt = run.sh([sys.executable, "-m", "pytest", "-q", "--tb=no", "-p", "no:cacheprovider",
                 "tests/test_loader.py::test_parse_week_day_first"], dirs[arm], timeout=300)
    meta["arms"][arm] = {"exit": p.returncode, "finished_s": end, "target_test": pt.stdout.strip().splitlines()[-1:]}


threads = [threading.Thread(target=go, args=(a,)) for a in arms]
for th in threads:
    th.start()
for th in threads:
    th.join()
(OUT / "race_meta.json").write_text(json.dumps(meta, indent=2))
print(json.dumps(meta["arms"], indent=2))
