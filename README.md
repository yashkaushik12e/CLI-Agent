# AI Code Reviewer

Context-aware AI code review for pull requests, with a real benchmark
proving how well it works not just a demo.

## Why

Most "AI code review" tools paste a diff into an LLM and call it done.
That misses obvious things, because a diff alone doesn't tell you what a
function does, what calls it, or what it depends on elsewhere in the
codebase. This project exists to do two things properly instead:

1. **Give the model real context** — not just the changed lines, but the
   full function, and related code from other files.
2. **Measure it honestly** — a labeled benchmark with real bugs, so you
   get an actual catch rate and false-positive rate instead of a vibe.

## What

- Reviews pull requests automatically via a GitHub Action, posting a
  comment with any bugs, security issues, or style problems found
- Understands changes in the context of the full function they belong to
- Follows cross-file relationships — if a function's behavior changes, it
  checks other files that call it or that it calls
- Comes with a 21-case labeled benchmark (real bugs + clean refactors) and
  a script that reports recall and false-positive rate —
  see [`benchmark/Readme.md`](benchmark/Readme.md) for actual results

## How

**Pipeline:**
```
git diff → parse into hunks → find enclosing function (AST)
    → find related code in other files (callers/callees)
    → send to LLM with structured prompt → parse JSON comments
```

**As a GitHub Action (recommended):**
1. Get a free API key at [openrouter.ai](https://openrouter.ai)
2. Add it as a repo secret named `OPENROUTER_API_KEY`
   (Settings → Secrets and variables → Actions)
3. Copy [`examples/ai-review-workflow.yml`](examples/ai-review-workflow.yml)
   into `.github/workflows/ai-review.yml` in your repo
4. Open a pull request — you'll get an automatic review comment

**As a local CLI:**
```bash
pip install -r requirements.txt
cp .env.example .env   # add your OPENROUTER_API_KEY
python cli.py /path/to/your/repo
```

**Running the benchmark yourself:**
```bash
python benchmark/run_benchmark.py
```

## Project layout

```
reviewer/          core pipeline (diff parsing, context, LLM client)
benchmark/         labeled test cases + scoring script + results
github_action/     entry point that runs in CI and posts PR comments
action.yml         the GitHub Action definition
examples/          workflow file to copy into your own repo
```

## Limitations (stated plainly)

- Python only — context assembly uses Python's `ast` module
- 21 benchmark cases is real, but not huge — enough to show methodology,
  not enough for strong statistical claims
- Uses a free-tier LLM by default, which is noisier than a paid model
  (see benchmark notes on run-to-run variance)
