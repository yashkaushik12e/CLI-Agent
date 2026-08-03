# Benchmark

This is what turns "I built an AI code reviewer" into "I built an AI code
reviewer that catches X% of real bugs with Y% false positives."

## Plan (fill in as you build)

1. `dataset/cases/` — each case is a folder with:
   - `original.py` (clean, working code)
   - `buggy.py` (same file with one injected bug)
   - `label.json` — `{"has_bug": true, "bug_line": 5, "bug_type": "null-check"}`
2. `inject_bugs.py` — script/helper for creating buggy variants systematically
   (start by hand-writing 15-20 realistic cases before automating)
3. `run_benchmark.py` — runs `reviewer.review` against every case, compares
   output to `label.json`, computes:
   - Recall: % of injected bugs actually caught
   - Precision: % of flagged comments that were real bugs
   - Breakdown by bug category (null-check, SQL injection, off-by-one, etc.)
4. `BENCHMARK.md` — final results table + methodology write-up (this is
   the part you show founders)

## Why hand-write the first 15-20 cases

Realistic bugs are what make this credible. Obviously-fake bugs (e.g.
`x = 1` changed to `x = 2`) will make your benchmark meaningless. Pull real
functions from open-source repos, then introduce bugs a human might
actually make (missing null check, off-by-one in a loop, wrong comparison
operator, unescaped SQL string, etc.)
