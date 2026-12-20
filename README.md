# Gemini Helium vs GPT vs Claude: Python coding test, 100 real runs

The data and code behind the Techtalk with Shaon video *"Gemini Helium vs GPT vs Claude: Python Coding Test, 100 Real Runs"*.

Google pitches Gemini Helium as making targeted edits instead of rewriting the code around them, while using over 40% fewer output tokens than Gemini 4 Hydrogen ([Google's post](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-helium/); those figures are from Google's internal tests). I tested that on a small synthetic Python repo with 8 planted bugs. Five AI setups each ran 10 tasks twice:

| Setup | Model | Tool |
|---|---|---|
| Gemini Helium | `gemini-helium` | Antigravity CLI |
| Gemini 4 Hydrogen | `gemini-4-hydrogen` | Antigravity CLI |
| Sonnet 5.5 (Antigravity) | `claude-sonnet-5-5` | Antigravity CLI |
| Sonnet 5.5 (Claude Code) | `claude-sonnet-5-5` | Claude Code |
| GPT-6.2 Sol (Codex) | `gpt-6.2-sol` | Codex CLI |

Every number in the video comes from `results/scores.csv` in this repo. All code and data are synthetic: the stores and products are invented.

## Results in one screen

| | Helium | Hydrogen | Sonnet (Antigravity) | Sonnet (Claude Code) | GPT-6.2 Sol |
|---|---|---|---|---|---|
| Scoped bugs fixed | 16/16 | 16/16 | 16/16 | 16/16 | 16/16 |
| Unrequested lines in scoped fixes | 0 | 0 | 0 | 0 | 0 |
| Vague tasks: asked what I meant | 0/4 | 0/4 | 0/4 | 0/4 | 0/4 |
| Vague tasks: said outright how it read the request | 0/4 | 0/4 | 3/4 | 1/4 | 0/4 |
| Vague tasks: flagged another possible meaning instead | 2/4 | 0/4 | 1/4 | 2/4 | 0/4 |
| Seconds per scoped fix (mean) | 18.4 | 20.8 | 20.3 | **8.7** | 14.7 |
| Output tokens per scoped fix (mean) | 781 | 1,051 | 869 | 636 | **343** |
| pytest runs per scoped fix (mean) | **1.00** | 2.31 | 2.19 | 2.12 | 1.44 |
| False claims in final summaries | 0 of 116 | 0 of 114 | 7 of 77 | 0 of 70 | 0 of 39 |
| Cost, all 20 runs (Google list price) | $1.43 | $1.07 | n/a | $1.16 (as reported) | n/a |

With a named function, every setup stayed inside it. With a vague prompt ("Make the forecast better", "Clean up the metrics module"), every setup changed 17 lines or more and none asked a question first. The full per-run tables are in [`results/summary.md`](results/summary.md). Helium wrote 20% fewer output tokens than Hydrogen over all 20 runs (26% fewer on the scoped fixes), but sent about twice as much uncached input, so it cost more at list price.

## What is in here

```
bench/                      the harness
  tasks/tasks.json          the 10 prompts (8 scoped, 2 vague) and the baseline commit
  answer_key.md             the 8 planted bugs and their minimal fixes (hidden from the models)
  run.py                    runs one setup on every task, from a fresh copy of the baseline each time
  score.py                  scores a run: target test, regressions, unrequested lines, claims
  report.py                 builds results/summary.md from results/scores.csv
  race.py                   the side-by-side "race" shown in the video (not part of the 100 runs)
  retail_forecast.bundle    the test repo at baseline commit 4f3563f, as a git bundle
repo_under_test/retail_forecast/   the same repo as plain files, to read in the browser
results/
  scores.csv                one row per run (100 rows), every scored metric
  summary.md                scorecard and per-run tables
  claims_*.csv              claims extracted from final summaries, and the manual review sheets
  vague_interpretation_review.csv   the hand-read label (and quote) for each of the 20 vague runs
  raw/<run>.diff            the exact change each run made (git diff -U0 against the baseline)
  raw/<run>.final.txt       the model's final summary; .final_full.txt is all of its text output
  raw/<run>.junit.xml       pytest results after the run
  raw/<run>.meta.json       command, model, timing and token usage for the run
  race/                     diffs and timing for the race
```

## Caveats

- **Why Antigravity CLI, not Gemini CLI?** Since June 2026 Gemini CLI no longer serves AI Pro, Ultra or free accounts (Google moved them to Antigravity CLI), and its model list (v0.74.1) has no Helium or Hydrogen. See [gemini-cli discussion 27274](https://github.com/google-gemini/gemini-cli/discussions/27274). The Gemini arms ran in `agy` 1.6.1.
- **Tools, not just models.** Each setup is a model inside a tool, and wall time includes the tool's start-up. Sonnet appears twice, in Antigravity and in Claude Code, so you can see how much the tool matters.
- **Tokens are not comparable across companies.** Each company has its own tokenizer, so compare output tokens within a company with more confidence than across companies.
- **Default thinking level** for every model, and two runs per task. That is enough to see large differences, not small ones.
- **A checker bug, fixed.** My first claim checker misread GPT summaries that quoted pytest totals ("19 passes and 7 failures" was read as 19 failures). The video shows the chart before and after the fix; `scores.csv` has the fixed numbers.
- **Audit, 20 Dec 2026** (this version). Before publishing the video I re-checked every number. Three changes: (1) the claim checker missed one false claim (Sonnet in Antigravity said six tests still fail; five did), so Sonnet in Antigravity is 7 false of 77, not 6 of 76; (2) the vague-prompt labels are now read by hand against one rule for every model, with the quote behind each label in `results/vague_interpretation_review.csv`, instead of an automatic rule that missed some runs; (3) Gemini cost now uses Google's list price for cached input ($0.075/M) and counts thinking tokens as output. Earlier versions of this repo had the older numbers.
- **Cost.** Gemini cost is Google's list price × tokens: $1.50/M uncached input, $0.075/M cached input, $7.50/M output including thinking. How much gets cached depends on the tool. Claude Code cost is as reported by Claude Code. Sonnet in Antigravity and GPT ran on subscription plans, so they have no per-run price.
- **Withheld files.** The raw agent transcripts and event logs are not published, because they contain details of my machine. Everything in `scores.csv` was computed from them; the diffs, summaries and test results here let you check the main findings independently. Local paths in the published files are replaced with `~`, `<project>` and `<scratch>`.
- An earlier batch of 40 runs was discarded because of a harness bug of mine and is not counted.

## Re-running it

You need Python 3, pytest and whichever CLIs you want to test (Antigravity CLI, Claude Code, Codex CLI).

```bash
git clone bench/retail_forecast.bundle bench/retail_forecast
cd bench/retail_forecast && python3 -m pytest -q   # baseline: 8 failed, 18 passed
```

Then see the header of `bench/run.py` for the setup names and options. Your times, tokens and wording will differ: models are not deterministic, and tools change between versions.

## Licence

Code under the MIT licence (see `LICENSE`). The synthetic data and results may be reused with credit to Techtalk with Shaon.
