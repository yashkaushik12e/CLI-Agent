"""
Runs the reviewer pipeline against every labeled case in dataset/cases/
and computes:

  - Recall (catch rate): of cases with a real bug, what % did we flag
    a comment on/near the actual bug line?
  - False positive rate: of clean cases (no bug), what % did we
    incorrectly flag something anyway?

Metrics are computed at the CASE level (did this case get a hit or not),
not per-comment, since each case has at most one labeled bug. This keeps
the numbers simple to state and defend: "caught 8/10 real bugs, false
alarmed on 1/5 clean cases."

Usage:
    python benchmark/run_benchmark.py
"""

import difflib
import glob
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from reviewer.diff_parser import parse_diff
from reviewer.review import review_hunks

CASES_DIR = os.path.join(os.path.dirname(__file__), "dataset", "cases")

# How many lines away from the labeled bug line still counts as a "hit".
# LLMs sometimes point at the line just before/after the exact bug line
# (e.g. the `if` vs the line inside it), so a little tolerance is fair.
LINE_TOLERANCE = 1


def make_diff(original_text: str, buggy_text: str, filename: str = "code.py") -> str:
    """Builds a unified diff between two versions of a file's source."""
    diff_lines = difflib.unified_diff(
        original_text.splitlines(keepends=True),
        buggy_text.splitlines(keepends=True),
        fromfile=filename,
        tofile=filename,
    )
    return "".join(diff_lines)


def run_case(case_dir: str):
    with open(os.path.join(case_dir, "original.py")) as f:
        original = f.read()
    with open(os.path.join(case_dir, "buggy.py")) as f:
        buggy = f.read()
    with open(os.path.join(case_dir, "label.json")) as f:
        label = json.load(f)

    diff_text = make_diff(original, buggy)
    hunks = parse_diff(diff_text)

    if not hunks:
        print(f"  [warn] no diff detected for case, skipping: {case_dir}")
        return [], label

    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "code.py"), "w") as f:
            f.write(buggy)
        comments = review_hunks(hunks, repo_path=tmp, use_multi_file_context=False)

    return comments, label


def evaluate():
    case_dirs = sorted(
        d for d in glob.glob(os.path.join(CASES_DIR, "*")) if os.path.isdir(d)
    )

    if not case_dirs:
        print(f"No cases found in {CASES_DIR}. Add cases first.")
        return

    total_buggy = 0
    caught_buggy = 0
    total_clean = 0
    false_alarmed_clean = 0
    serious_false_alarmed_clean = 0
    per_case_results = []

    for case_dir in case_dirs:
        case_name = os.path.basename(case_dir)
        print(f"Running: {case_name} ...")

        try:
            comments, label = run_case(case_dir)
        except Exception as e:
            print(f"  [ERROR] {case_name} failed, skipping: {e}")
            continue

        flagged_lines = [c.line for c in comments]
        flagged_details = [
            {"line": c.line, "severity": c.severity, "category": c.category, "comment": c.comment}
            for c in comments
        ]

        if label["has_bug"]:
            total_buggy += 1
            bug_line = label["bug_line"]
            hit = any(abs(l - bug_line) <= LINE_TOLERANCE for l in flagged_lines)
            if hit:
                caught_buggy += 1
            per_case_results.append(
                {
                    "case": case_name,
                    "type": "buggy",
                    "bug_type": label.get("bug_type"),
                    "expected_line": bug_line,
                    "flagged_lines": flagged_lines,
                    "flagged_details": flagged_details,
                    "result": "CAUGHT" if hit else "MISSED",
                }
            )
        else:
            total_clean += 1
            false_alarm = len(flagged_lines) > 0
            # A stricter view: only count it as a "real" false alarm if the
            # model raised something at medium/high severity, or flagged it
            # as a bug/security issue. Low-severity style nitpicks on clean
            # code are a much milder failure mode than a fabricated bug or
            # security claim, so they're worth reporting separately.
            serious_false_alarm = any(
                c.severity in ("high", "medium") or c.category in ("bug", "security")
                for c in comments
            )
            if false_alarm:
                false_alarmed_clean += 1
            if serious_false_alarm:
                serious_false_alarmed_clean += 1
            per_case_results.append(
                {
                    "case": case_name,
                    "type": "clean",
                    "flagged_lines": flagged_lines,
                    "flagged_details": flagged_details,
                    "result": "FALSE ALARM" if false_alarm else "CORRECTLY QUIET",
                }
            )

    print("\n" + "=" * 60)
    print("PER-CASE RESULTS")
    print("=" * 60)
    for r in per_case_results:
        print(f"  [{r['result']:16}] {r['case']}  (flagged: {r['flagged_lines']})")

    recall = caught_buggy / total_buggy if total_buggy else 0.0
    fp_rate = false_alarmed_clean / total_clean if total_clean else 0.0
    serious_fp_rate = serious_false_alarmed_clean / total_clean if total_clean else 0.0

    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Buggy cases:  {caught_buggy}/{total_buggy} caught  (recall = {recall:.0%})")
    print(f"Clean cases:  {false_alarmed_clean}/{total_clean} false-alarmed  (false positive rate = {fp_rate:.0%})")
    print(f"  of which:   {serious_false_alarmed_clean}/{total_clean} were bug/security or medium+ severity "
          f"(serious false positive rate = {serious_fp_rate:.0%})")

    # Write results out so they can be pasted into BENCHMARK.md
    results_path = os.path.join(os.path.dirname(__file__), "results.json")
    with open(results_path, "w") as f:
        json.dump(
            {
                "recall": recall,
                "false_positive_rate": fp_rate,
                "serious_false_positive_rate": serious_fp_rate,
                "total_buggy": total_buggy,
                "caught_buggy": caught_buggy,
                "total_clean": total_clean,
                "false_alarmed_clean": false_alarmed_clean,
                "serious_false_alarmed_clean": serious_false_alarmed_clean,
                "per_case_results": per_case_results,
            },
            f,
            indent=2,
        )
    print(f"\nFull results written to {results_path}")


if __name__ == "__main__":
    evaluate()
