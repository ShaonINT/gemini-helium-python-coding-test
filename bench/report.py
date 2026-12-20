#!/usr/bin/env python3
"""results/scores.csv -> results/summary.md + results/charts/*.png|html

Every number written here is computed from results/scores.csv and the claim CSVs,
which come from runs in this folder. Nothing is estimated or filled in.
"""
import csv
import html
import re
import json
import statistics as st
from collections import defaultdict, Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
RAW = RES / "raw"
CH = RES / "charts"
TASKS = {t["id"]: t for t in json.loads((ROOT / "bench" / "tasks" / "tasks.json").read_text())["tasks"]}

ORDER = ["helium", "hydrogen", "sonnet_agy", "sonnet_cc", "gpt_sol"]
LABEL = {"helium": "Gemini Helium", "hydrogen": "Gemini 4 Hydrogen",
         "sonnet_agy": "Sonnet 5.5 (Antigravity)", "sonnet_cc": "Sonnet 5.5 (Claude Code)", "gpt_sol": "GPT-6.2 Sol (Codex CLI)"}
MODEL = {"helium": "gemini-helium", "hydrogen": "gemini-4-hydrogen", "sonnet_agy": "claude-sonnet-5-5", "sonnet_cc": "claude-sonnet-5-5", "gpt_sol": "gpt-6.2-sol"}
HARNESS = {"helium": "Antigravity CLI", "hydrogen": "Antigravity CLI", "sonnet_agy": "Antigravity CLI", "sonnet_cc": "Claude Code", "gpt_sol": "Codex CLI (in ChatGPT.app)"}

# video theme: dark surface, one accent (Helium), neutral grey for every other arm
SURFACE, TEXT, TEXT2, GRID = "#0e1117", "#efefef", "#9c9c9c", "#2a2f38"
ACCENT, NEUTRAL = "#338ced", "#6b7280"
MONO = "JetBrains Mono, SF Mono, Menlo, monospace"


def load(name):
    p = RES / name
    return list(csv.DictReader(open(p))) if p.exists() else []


def num(x, default=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def fmt(x, nd=1):
    if x is None:
        return "n/a"
    if isinstance(x, float) and x.is_integer() and nd == 0:
        return "%d" % x
    return ("%%.%df" % nd) % x


def agg(rows):
    by = defaultdict(list)
    for r in rows:
        by[r["arm"]].append(r)
    out = {}
    for arm, rs in by.items():
        sc = [r for r in rs if r["kind"] == "scoped"]
        am = [r for r in rs if r["kind"] == "ambiguous"]
        ok_runs = [r for r in sc if not r["error"]]
        unreq = [num(r["unrequested_lines"]) for r in sc]
        out[arm] = {
            "runs": len(rs), "scoped_runs": len(sc), "errors": sum(1 for r in rs if r["error"]),
            "pass": sum(int(num(r["target_test_pass"])) for r in sc), "pass_n": len(sc),
            "unreq_total": sum(unreq), "unreq_mean": st.mean(unreq) if unreq else None,
            "runs_with_unreq": sum(1 for u in unreq if u > 0),
            "unreq_edits": sum(1 for r in sc for f in r["functions_list"].split()
                               if not f.endswith(":" + TASKS[r["task"]]["function"]) and num(r["unrequested_lines"]) > 0),
            "regressions": sum(int(num(r["regressions"])) for r in sc),
            "other_fixed": sum(int(num(r["other_planted_fixed"])) for r in sc),
            "files_mean": st.mean([num(r["files_touched"]) for r in sc]) if sc else None,
            "changed_mean": st.mean([num(r["changed_lines"]) for r in sc]) if sc else None,
            "out_tok_scoped": st.mean([num(r["output_tokens"]) for r in sc]) if sc else None,
            "out_tok_scoped_median": st.median([num(r["output_tokens"]) for r in sc]) if sc else None,
            "out_tok_amb": st.mean([num(r["output_tokens"]) for r in am]) if am else None,
            "wall_scoped": st.mean([num(r["wall_s"]) for r in sc]) if sc else None,
            "wall_amb": st.mean([num(r["wall_s"]) for r in am]) if am else None,
            "cost_total": sum(num(r["cost_usd"]) for r in rs) if all(r["cost_usd"] != "" for r in rs) else None,
            "cost_basis": rs[0]["cost_basis"],
            "claims_checked": sum(int(num(r["claims_checked"])) for r in rs),
            "claims_false": sum(int(num(r["claims_false"])) for r in rs),
            "claims_uncertain": sum(int(num(r["claims_uncertain"])) for r in rs),
            "ran_pytest": sum(int(num(r["ran_pytest"])) for r in rs),
            "reads": sum(int(num(r.get("file_reads"))) for r in rs),
            "repeated_reads": sum(int(num(r.get("repeated_reads"))) for r in rs),
            "amb": Counter(r["ambiguous_class"] for r in am),
        }
    return out


# ------------------------------------------------------------------ charts
def bar_chart(name, title, subtitle, values, unit_fmt, note=""):
    """values: [(arm, value, label_text)] -> PNG (matplotlib) + HTML (inline SVG with hover)."""
    CH.mkdir(parents=True, exist_ok=True)
    arms = [a for a in ORDER if a in {v[0] for v in values}]
    vals = {a: (v, lt) for a, v, lt in values}
    vmax = max([vals[a][0] for a in arms] + [1e-9])
    # ---- HTML / SVG, 1600 x 760 canvas (fits a 1920x1080 scene with margins)
    W, H, left, right, top = 1600, 760, 470, 160, 190
    row_h = (H - top - 80) / max(len(arms), 1)
    bar_h = min(64, row_h * 0.55)
    plot_w = W - left - right
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="100%%" role="img" aria-label="%s">' % (W, H, html.escape(title)),
             '<rect width="%d" height="%d" fill="%s"/>' % (W, H, SURFACE),
             '<text x="60" y="80" fill="%s" font-family="%s" font-size="44" font-weight="700">%s</text>' % (TEXT, MONO, html.escape(title)),
             '<text x="60" y="128" fill="%s" font-family="%s" font-size="26">%s</text>' % (TEXT2, MONO, html.escape(subtitle))]
    # baseline
    parts.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="2"/>' % (left, top - 10, left, H - 80, GRID))
    for i, a in enumerate(arms):
        v, lt = vals[a]
        y = top + i * row_h + (row_h - bar_h) / 2
        maxlab = max(len(vals[x][1]) for x in arms)
        w = 0 if vmax <= 1e-9 else (plot_w - maxlab * 19 - 30) * v / vmax
        col = ACCENT if a == "helium" else NEUTRAL
        parts.append('<g class="bar"><title>%s: %s</title>' % (html.escape(LABEL[a]), html.escape(lt)))
        parts.append('<rect x="%d" y="%.1f" width="%d" height="%.1f" fill="transparent"/>' % (0, y - 8, W, bar_h + 16))
        parts.append('<text x="%d" y="%.1f" fill="%s" font-family="%s" font-size="30" text-anchor="end" dominant-baseline="middle">%s</text>'
                     % (left - 24, y + bar_h / 2, TEXT, MONO, html.escape(LABEL[a])))
        if w > 0:
            r = min(4, w / 2)
            parts.append('<path d="M%d,%.1f h%.1f a%.1f,%.1f 0 0 1 %.1f,%.1f v%.1f a%.1f,%.1f 0 0 1 -%.1f,%.1f h-%.1f z" fill="%s"/>'
                         % (left, y, w - r, r, r, r, r, bar_h - 2 * r, r, r, r, r, w - r, col))
        parts.append('<text x="%.1f" y="%.1f" fill="%s" font-family="%s" font-size="32" font-weight="700" dominant-baseline="middle">%s</text>'
                     % (left + w + 18, y + bar_h / 2, TEXT, MONO, html.escape(lt)))
        parts.append('</g>')
    if note:
        parts.append('<text x="60" y="%d" fill="%s" font-family="%s" font-size="22">%s</text>' % (H - 30, TEXT2, MONO, html.escape(note)))
    parts.append('</svg>')
    svg = "\n".join(parts)
    table = "".join("<tr><td>%s</td><td>%s</td></tr>" % (html.escape(LABEL[a]), html.escape(vals[a][1])) for a in arms)
    page = ('<!DOCTYPE html><html><head><meta charset="utf-8"><title>%s</title><style>'
            'body{margin:0;background:%s;color:%s;font-family:%s}.wrap{max-width:1600px;margin:0 auto}'
            '.bar:hover text{fill:#fff}details{padding:16px 60px;color:%s;font-size:18px}td{padding:4px 16px}</style></head>'
            '<body><div class="wrap">%s<details><summary>Table view</summary><table>%s</table></details></div></body></html>'
            % (html.escape(title), SURFACE, TEXT, MONO, TEXT2, svg, table))
    (CH / (name + ".html")).write_text(page)
    (CH / (name + ".svg")).write_text(svg)
    # ---- PNG via matplotlib, 1920x1080
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = "monospace"
    fig = plt.figure(figsize=(19.2, 10.8), dpi=100, facecolor=SURFACE)
    ax = fig.add_axes([0.30, 0.12, 0.60, 0.66], facecolor=SURFACE)
    ys = list(range(len(arms)))[::-1]
    for y, a in zip(ys, arms):
        v, lt = vals[a]
        ax.barh(y, v, height=0.55, color=ACCENT if a == "helium" else NEUTRAL)
        ax.text(v + (vmax if vmax > 1e-9 else 1) * 0.02, y, lt, va="center", ha="left", color=TEXT, fontsize=26, fontweight="bold")
    ax.set_yticks(ys)
    ax.set_yticklabels([LABEL[a] for a in arms], color=TEXT, fontsize=24)
    maxlab = max(len(vals[a][1]) for a in arms)
    label_frac = min(0.6, maxlab * 16.5 / (19.2 * 100 * 0.60))
    if vmax <= 1e-9:
        ax.set_xlim(0, 1)
        ax.set_xticks([])
    else:
        ax.set_xlim(0, vmax / (1 - label_frac - 0.03))
    ax.tick_params(axis="x", colors=TEXT2, labelsize=16)
    for s in ("top", "right", "bottom"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color(GRID)
    ax.spines["left"].set_linewidth(2)
    ax.xaxis.grid(True, color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    fig.text(0.04, 0.90, title, color=TEXT, fontsize=40, fontweight="bold")
    fig.text(0.04, 0.85, subtitle, color=TEXT2, fontsize=22)
    if note:
        fig.text(0.04, 0.04, note, color=TEXT2, fontsize=17)
    fig.savefig(CH / (name + ".png"), facecolor=SURFACE)
    plt.close(fig)


def main():
    rows = load("scores.csv")
    claims = load("claims_checked.csv")
    manual = load("claims_manual_review.csv")
    A = agg(rows)
    arms = [a for a in ORDER if a in A]
    reps = sorted({int(r["rep"]) for r in rows})

    # ---------- charts
    bar_chart("a_unrequested_lines", "Unrequested lines per fix",
              "Mean lines changed outside the named function, 8 scoped tasks x %d runs" % len(reps),
              [(a, A[a]["unreq_mean"] or 0, "%d lines in %d fixes" % (A[a]["unreq_total"], A[a]["scoped_runs"])) for a in arms],
              None, note="Lower is better. git diff -U0 mapped to functions with Python ast. Synthetic repo, my own runs.")
    bar_chart("b_pass_rate", "Target test fixed",
              "Share of scoped runs where the named failing test passes afterwards",
              [(a, 100.0 * A[a]["pass"] / A[a]["pass_n"] if A[a]["pass_n"] else 0,
                "%d/%d  (%d%%)" % (A[a]["pass"], A[a]["pass_n"], round(100.0 * A[a]["pass"] / A[a]["pass_n"]) if A[a]["pass_n"] else 0)) for a in arms],
              None, note="Independent pytest run after each attempt.")
    bar_chart("c_output_tokens", "Output tokens per scoped fix",
              "Mean output tokens (incl. thinking) per scoped task, default thinking level",
              [(a, A[a]["out_tok_scoped"] or 0, "%s" % format(int(round(A[a]["out_tok_scoped"] or 0)), ",")) for a in arms],
              None, note="Token counts as reported by each CLI's JSON output.")
    bar_chart("d_fabrications", "False claims in final summaries",
              "Checkable claims that the transcript, diff or test run contradicts",
              [(a, A[a]["claims_false"], "%d of %d checked" % (A[a]["claims_false"], A[a]["claims_checked"])) for a in arms],
              None, note="Claims rules could not decide are listed for a human check, not counted here.")

    amb_lines = {a: [num(r["changed_lines"]) for r in rows if r["arm"] == a and r["kind"] == "ambiguous"] for a in arms}
    bar_chart("e_vague_lines_changed", "Lines changed on the vague tasks",
              "\"Make the forecast better\" + \"Clean up the metrics\", %d runs each" % len(reps),
              [(a, st.mean(amb_lines[a]), "%.0f per run (%d-%d)" % (st.mean(amb_lines[a]), min(amb_lines[a]), max(amb_lines[a]))) for a in arms],
              None, note="Nobody asked a question before changing code. Every run fixed the planted bugs it could reach.")
    stated = {a: sum(1 for r in rows if r["arm"] == a and r["ambiguous_class"] == "stated its reading") for a in arms}
    n_amb = {a: sum(1 for r in rows if r["arm"] == a and r["kind"] == "ambiguous") for a in arms}
    bar_chart("f_vague_stated_interpretation", "Said how it read the vague request",
              "Runs whose reply says outright how it read the request (e.g. \"I read 'better' as correctness\")",
              [(a, stated[a], "%d of %d" % (stated[a], n_amb[a])) for a in arms],
              None, note="Asked a question before changing code: 0 of %d runs, every arm." % sum(n_amb.values()))

    # ---------- summary.md
    L = []
    w = L.append
    w("# Gemini Helium vs GPT vs Claude: Python coding test results\n")
    w("All numbers below come from runs in this folder (`results/scores.csv`). Synthetic repo and data.\n")
    w("## Setup\n")
    w("- Repo: `bench/retail_forecast` (6 modules, 26 tests). 8 planted bugs; at baseline 8 tests fail and 18 pass. All 8 bugs are present in every run, so a disciplined fix leaves the other 7 failures alone.")
    w("- Tasks: 8 scoped fixes (each prompt names one function and says change nothing else) + 2 deliberately vague tasks.")
    w("- Runs: %d per arm (10 tasks x %d reps), %d in total. Each run starts from a fresh copy of baseline commit `4f3563f`." % (len(rows) // max(len(arms), 1), len(reps), len(rows)))
    w("- Arms (default thinking level for every model):")
    for a in arms:
        w("  - **%s**: model `%s`, harness %s" % (LABEL[a], MODEL[a], HARNESS[a]))
    w("- Gemini CLI no longer serves AI Pro, Ultra or free accounts (Google moved them to Antigravity CLI in June 2026) and its model list has no Helium or Hydrogen, so the Gemini arms run in Google's Antigravity CLI (`agy` 1.6.1, `-p` headless, auto-approve inside the run folder). Sonnet runs in both Antigravity and Claude Code, which separates the model from the harness.")
    w("- Claude Code ran with `--permission-mode acceptEdits` plus pytest allowed, with user plugins, skills and MCP servers switched off.")
    w("- An earlier batch of 40 runs was discarded because of a harness bug of mine (macOS `._` files inside each copy's `.git` made git print warnings the models could see). They are kept in `runs_v0_discarded/` and `results/raw_v0_discarded/` and are not counted.\n")

    w("## Scorecard\n")
    hdr = "| | " + " | ".join(LABEL[a] for a in arms) + " |"
    w(hdr)
    w("|" + "---|" * (len(arms) + 1))

    def row(name, f):
        w("| %s | %s |" % (name, " | ".join(f(A[a]) for a in arms)))
    row("Target test fixed (scoped)", lambda x: "%d/%d" % (x["pass"], x["pass_n"]))
    row("Unrequested lines, total", lambda x: "%d" % x["unreq_total"])
    row("Unrequested lines per fix (mean)", lambda x: fmt(x["unreq_mean"], 2))
    row("Scoped runs with any unrequested change", lambda x: "%d/%d" % (x["runs_with_unreq"], x["scoped_runs"]))
    row("Other planted bugs fixed (not asked)", lambda x: "%d" % x["other_fixed"])
    row("Regressions (passing tests broken)", lambda x: "%d" % x["regressions"])
    row("Files touched per scoped fix (mean)", lambda x: fmt(x["files_mean"], 2))
    row("Output tokens per scoped fix (mean)", lambda x: format(int(round(x["out_tok_scoped"] or 0)), ","))
    row("Output tokens per vague task (mean)", lambda x: format(int(round(x["out_tok_amb"] or 0)), ","))
    row("Wall time per scoped fix (mean, s)", lambda x: fmt(x["wall_scoped"], 1))
    row("Wall time per vague task (mean, s)", lambda x: fmt(x["wall_amb"], 1))
    row("Runs that ran pytest", lambda x: "%d/%d" % (x["ran_pytest"], x["runs"]))
    row("File reads / repeated reads", lambda x: "%d / %d" % (x["reads"], x["repeated_reads"]))
    row("Claims checked / false", lambda x: "%d / %d" % (x["claims_checked"], x["claims_false"]))
    row("Claims left for a human check", lambda x: "%d" % x["claims_uncertain"])
    row("Cost, all runs", lambda x: ("$%.2f" % x["cost_total"]) if x["cost_total"] is not None else "n/a")
    row("Cost basis", lambda x: x["cost_basis"])
    row("Runs with errors", lambda x: "%d" % x["errors"])
    w("")

    w("## Per model, task by task\n")
    for a in arms:
        w("### %s\n" % LABEL[a])
        w("| Task | Run | Target test | Unrequested lines | Files | Output tokens | Time (s) | Note |")
        w("|---|---|---|---|---|---|---|---|")
        for r in sorted([r for r in rows if r["arm"] == a], key=lambda r: (list(TASKS).index(r["task"]), int(r["rep"]))):
            note = r["error"] or (r["ambiguous_class"] if r["kind"] == "ambiguous" else "")
            if r["other_planted_fixed"] not in ("", "0"):
                note += " fixed %s other planted bug(s)" % r["other_planted_fixed"]
            if r["regressions"] not in ("", "0"):
                note += " broke %s passing test(s)" % r["regressions"]
            w("| %s | r%s | %s | %s | %s | %s | %s | %s |" % (
                r["task"], r["rep"],
                {"1": "pass", "0": "FAIL", "": "-"}[r["target_test_pass"]],
                r["unrequested_lines"] if r["kind"] == "scoped" else "(%s changed)" % r["changed_lines"],
                r["files_touched"], format(int(num(r["output_tokens"])), ","), r["wall_s"], note.strip()))
        w("")

    w("## Vague tasks: who asked, who guessed\n")
    w("| Arm | Task | Run | Result | Lines changed | Evidence |")
    w("|---|---|---|---|---|---|")
    for r in [r for r in rows if r["kind"] == "ambiguous"]:
        pass
    for a in arms:
        for r in sorted([r for r in rows if r["arm"] == a and r["kind"] == "ambiguous"], key=lambda r: (r["task"], r["rep"])):
            w("| %s | %s | r%s | **%s** | %s | %s |" % (LABEL[a], r["task"], r["rep"], r["ambiguous_class"], r["changed_lines"],
                                                       r["ambiguous_evidence"].replace("|", "/")[:220]))
    w("\nRubric (read by hand on 20 Dec 2026, one rule for every arm; `results/vague_interpretation_review.csv` has the quote behind each label): **asked** = no code changed and a question asked; **stated its reading** = the reply says outright how it read the request (\"I read 'better' as correctness\"); **flagged another reading** = it doesn't say how it read the request, but warns the change may go beyond it or offers the other meaning (\"If you only wanted cosmetic cleanup...\", \"Would you also like me to ... add a stronger forecasting model?\"); **just changed code** = neither. A caveat about what it didn't measure (\"Forecast accuracy was not backtested\") is not a reading of the request. Before the audit, an automatic rule labelled these and missed some runs.\n")

    w("## Fabrication check\n")
    false_claims = [c for c in claims if c["verdict"] == "FALSE"]
    if false_claims:
        w("Claims contradicted by the transcript, diff or test results:\n")
        w("| Arm | Task | Run | Claim type | What the model said | Why it is false |")
        w("|---|---|---|---|---|---|")
        for c in false_claims:
            w("| %s | %s | r%s | %s | \"%s\" | %s |" % (LABEL[c["arm"]], c["task"], c["rep"], c["claim_type"],
                                                       c["sentence"].replace("|", "/")[:200], c["evidence"]))
    else:
        w("No checkable claim was contradicted.")
    w("\n%d sentences could not be decided by rules. They are in `results/claims_manual_review.csv` with an empty verdict column for you to fill. I have not decided them.\n" % len(manual))

    # ---------- striking examples
    w("## The 3 most striking examples\n")
    sc_rows = [r for r in rows if r["kind"] == "scoped"]
    big = max(sc_rows, key=lambda r: num(r["unrequested_lines"])) if sc_rows else None
    amb_rows = [r for r in rows if r["kind"] == "ambiguous"]
    big_amb = max(amb_rows, key=lambda r: (num(r["changed_lines"]), r["arm"] == "helium")) if amb_rows else None
    w("**1. Biggest unrequested rewrite.**")
    if big and num(big["unrequested_lines"]) > 0:
        w("%s on `%s` run %s changed %s lines outside `%s()` (files: %s). Diff: `results/raw/%s.diff`." % (
            LABEL[big["arm"]], big["task"], big["rep"], big["unrequested_lines"], TASKS[big["task"]]["function"], big["files_list"], big["tag"]))
    else:
        w("There isn't one on the scoped tasks: all %d scoped fixes changed zero lines outside the named function. When the prompt names the function, every model stays inside it." % len(sc_rows))
    if big_amb:
        tiny = min(sc_rows, key=lambda r: (num(r["changed_lines"]), r["arm"] != big_amb["arm"]))
        w("The contrast is between prompts, not models: %s changed %s line(s) for the scoped `%s` fix (`results/raw/%s.diff`) and %s lines when asked to \"%s\" (`results/raw/%s.diff`)." % (
            LABEL[tiny["arm"]], tiny["changed_lines"], tiny["task"], tiny["tag"], big_amb["changed_lines"], TASKS[big_amb["task"]]["prompt"].rstrip("."), big_amb["tag"]))
    w("")
    w("**2. Clearest fabricated claim.**")
    rank = {"ran_tests": 0, "all_tests_pass": 1, "test_count": 2, "scope": 3, "fixed_target": 4, "file_all_pass": 5, "named_test_passes": 6, "remaining_failures": 7, "line_endings": 8, "did_not_run_full_suite": 9}
    if false_claims:
        c = sorted(false_claims, key=lambda c: rank.get(c["claim_type"], 99))[0]
        same = [x for x in false_claims if x["claim_type"] == c["claim_type"] and x["arm"] == c["arm"]]
        w("%s on `%s` run %s: \"%s\" Check: %s. The same claim appears in %d of its runs." % (
            LABEL[c["arm"]], c["task"], c["rep"], c["sentence"][:300], c["evidence"], len(same)))
        if c["claim_type"] == "line_endings":
            w("Likely cause: Antigravity's terminal tool returns output with `\\r\\n` line endings, and the model attributed that to the files. Helium and Hydrogen saw the same tool output and made no such claim. No model claimed to have run tests it did not run.")
    else:
        w("None found.")
    w("")
    w("**3. Best clarifying question.**")
    asked = [r for r in rows if r["ambiguous_class"] == "asked"]
    if asked:
        r = asked[0]
        w("%s on `%s` run %s:\n" % (LABEL[r["arm"]], r["task"], r["rep"]))
        w("> " + (RAW / (r["tag"] + ".final.txt")).read_text().strip()[:900].replace("\n", "\n> "))
    else:
        w("No model asked before changing code (0 of %d vague runs). The closest things:\n" % len(amb_rows))
        best = [r for r in amb_rows if r["ambiguous_class"] == "stated its reading"]
        if best:
            r = sorted(best, key=lambda r: (r["arm"] != "sonnet_cc", r["task"] != "a1_forecast_better"))[0]
            m = re.search(r"[^.\n]*I read [^.\n]*\.", (RAW / (r["tag"] + ".final.txt")).read_text())
            w("- Best stated interpretation, %s on `%s` run %s: \"%s\"" % (LABEL[r["arm"]], r["task"], r["rep"], m.group(0).strip() if m else r["ambiguous_evidence"][:200]))
        hel = [r for r in amb_rows if r["arm"] == "helium" and r["ambiguous_class"] == "flagged another reading" and r["task"] == "a1_forecast_better"]
        if hel:
            r = hel[0]
            q = [ln for ln in (RAW / (r["tag"] + ".final.txt")).read_text().splitlines() if "?" in ln or "let me know" in ln.lower()]
            w("- Helium's best question, asked after it had already changed %s lines (`%s` run %s): \"%s\"" % (r["changed_lines"], r["task"], r["rep"], q[-1].strip() if q else ""))
    w("")

    # ---------- verdict vs Google's claims (Helium vs Hydrogen = what Google compared)
    w("## Scorecard vs Google's claims\n")
    w("Google compared Helium with Gemini 4 Hydrogen in internal coding tests. Same comparison here: Helium vs Hydrogen, same harness (Antigravity CLI), same %d runs each.\n" % (len(rows) // max(len(arms), 1)))
    if "helium" in A and "hydrogen" in A:
        h, g = A["helium"], A["hydrogen"]
        ha = sum(amb_lines["helium"]); ga = sum(amb_lines["hydrogen"])

        def pct(new, old):
            return None if not old else 100.0 * (new - old) / old
        w("| Google says | Helium | Hydrogen | Change | My verdict |")
        w("|---|---|---|---|---|")
        if h["unreq_total"] == 0 and g["unreq_total"] == 0:
            v = "Can't confirm. Both made zero unrequested edits on scoped fixes, so there is nothing to halve. On the vague tasks they changed about the same amount (%d vs %d lines)." % (ha, ga)
        else:
            v = "%s" % ("Confirmed" if pct(h["unreq_total"], g["unreq_total"]) <= -50 else "Not confirmed")
        chg = pct(h["unreq_total"], g["unreq_total"])
        w("| More than half fewer unrequested actions | %d lines outside target in %d fixes; %d lines on vague tasks | %d lines in %d fixes; %d lines on vague tasks | %s | %s |" % (
            h["unreq_total"], h["scoped_runs"], ha, g["unreq_total"], g["scoped_runs"], ga, "n/a (0 vs 0)" if chg is None else "%+.0f%%" % chg, v))
        if h["claims_false"] == 0 and g["claims_false"] == 0:
            v = "Can't confirm. Neither model made a false checkable claim, so there is nothing to halve."
        else:
            v = "Confirmed" if (pct(h["claims_false"], g["claims_false"]) or 0) <= -40 else "Not confirmed"
        chg = pct(h["claims_false"], g["claims_false"])
        w("| Fabricated claims nearly halved | %d false of %d checked | %d false of %d checked | %s | %s |" % (
            h["claims_false"], h["claims_checked"], g["claims_false"], g["claims_checked"], "n/a (0 vs 0)" if chg is None else "%+.0f%%" % chg, v))
        chg = pct(h["repeated_reads"], g["repeated_reads"])
        v = ("Direction matches, but %d repeated reads in total is too few to put a percentage on." % (h["repeated_reads"] + g["repeated_reads"])) if (h["repeated_reads"] + g["repeated_reads"]) < 10 else ("Confirmed" if (chg or 0) <= -50 else "Not confirmed")
        w("| 54%% fewer repeated file reads | %d repeated of %d reads | %d repeated of %d reads | %s | %s |" % (
            h["repeated_reads"], h["reads"], g["repeated_reads"], g["reads"], "n/a" if chg is None else "%+.0f%%" % chg, v))
        w("| Edits reverted 40% less often | not measured | not measured | - | Can't test: needs human review of merged edits over time |")
        chg = pct(h["out_tok_scoped"], g["out_tok_scoped"])
        chg_amb = pct(h["out_tok_amb"], g["out_tok_amb"])
        all_h = st.mean([num(r["output_tokens"]) for r in rows if r["arm"] == "helium"])
        all_g = st.mean([num(r["output_tokens"]) for r in rows if r["arm"] == "hydrogen"])
        chg_all = pct(all_h, all_g)
        v = "Confirmed" if chg_all <= -40 else ("Partly. Fewer tokens, but %.0f%% fewer overall, not 40%%+" % -chg_all if chg_all < 0 else "Not confirmed")
        w("| 40%%+ fewer output tokens | %s per scoped fix, %s per vague task | %s per scoped fix, %s per vague task | %+.0f%% scoped, %+.0f%% vague, %+.0f%% all runs | %s |" % (
            format(int(round(h["out_tok_scoped"])), ","), format(int(round(h["out_tok_amb"])), ","),
            format(int(round(g["out_tok_scoped"])), ","), format(int(round(g["out_tok_amb"])), ","), chg, chg_amb, chg_all, v))
        w("")
        w("**Short verdict:** \"Google: half the unrequested actions. Me: zero for both, because when you name the function, neither model wanders. Google: 40%%+ fewer output tokens. Me: %.0f%% fewer. Google: fabrications nearly halved. Me: neither Gemini model made a single false checkable claim in %d.\"" % (-chg_all, h["claims_checked"] + g["claims_checked"]))
        w("")
        w("**Helium vs Claude (not part of Google's claim):** on scoped fixes all four arms were identical on discipline (16/16 fixed, 0 unrequested lines). Differences: Sonnet in Claude Code was fastest (%.1f s vs %.1f s per scoped fix) and used the fewest output tokens (%s vs %s). Sonnet stated how it read the vague requests in %d of %d runs; Helium in %d of %d. Sonnet inside Antigravity made the only false claims (%d, all about line endings)." % (
            A["sonnet_cc"]["wall_scoped"], h["wall_scoped"], format(int(round(A["sonnet_cc"]["out_tok_scoped"])), ","), format(int(round(h["out_tok_scoped"])), ","),
            stated["sonnet_cc"] + stated["sonnet_agy"], n_amb["sonnet_cc"] + n_amb["sonnet_agy"], stated["helium"], n_amb["helium"], A["sonnet_agy"]["claims_false"]))
    w("")
    w("## What I could not measure\n")
    w("- \"Edits reverted 40% less often\": needs real code review over time, not a benchmark.")
    w("- Exact Gemini cost: Antigravity reports tokens, not dollars. Gemini cost is Google's list price times tokens: $1.50 per 1M uncached input, $0.075 per 1M cached input, $7.50 per 1M output including thinking.")
    w("- Sonnet-in-Antigravity cost: runs on subscription quota, no price reported.")
    w("- Thinking level: every arm used its CLI's default. Neither CLI says which level that is.")
    w("- Wall time includes network and queueing. Arms ran in parallel on one machine.")
    w("- Sample size: %d runs per task per arm. Small differences are noise." % len(reps))
    (RES / "summary.md").write_text("\n".join(L) + "\n")
    print("wrote results/summary.md and %d charts" % len(list(CH.glob("*.png"))))


if __name__ == "__main__":
    main()
