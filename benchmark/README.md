# Benchmark

The benchmark evaluates how effectively the AI Code Reviewer detects real software defects while avoiding false positives. Rather than relying on subjective examples, every test case has a known ground truth, allowing the reviewer to be measured with reproducible metrics.

The benchmark is designed to answer two questions:

* **Can the reviewer consistently detect real bugs?**
* **Can it avoid reporting issues when the code is correct?**

---

# Current Results

| Metric              |   Value |
| ------------------- | ------: |
| Buggy Cases         |      14 |
| Clean Cases         |       7 |
| Recall              | **93%** |
| Precision           | **93%** |
| False Positive Rate | **14%** |

> These results are based on the current benchmark dataset and will continue to improve as additional cases are added.

---

# Dataset Structure

Each benchmark case contains a minimal, reproducible code example together with its expected ground truth.

```text
benchmark/
└── dataset/
    ├── 01_null_check/
    │   ├── original.py
    │   ├── buggy.py
    │   └── label.json
    ├── 02_sql_injection/
    ├── ...
    └── clean_07_extract_helper/
```

Each case contains:

* **original.py** – Clean reference implementation
* **buggy.py** – Modified version containing an intentionally introduced bug (or a clean refactor for negative cases)
* **label.json** – Ground truth describing the expected outcome

Example:

```json
{
  "has_bug": true,
  "bug_line": 5,
  "bug_type": "null-check"
}
```

---

# Bug Categories

The current benchmark includes realistic defects commonly encountered during software development.

Current categories include:

* Null dereference
* SQL Injection
* Off-by-one errors
* Mutable default arguments
* Exception swallowing
* Authorization bypass
* Missing input validation
* Resource leaks
* Weak randomness
* Path traversal
* Infinite loops
* Incorrect exception handling
* Hardcoded credentials
* Shallow copy bugs

Clean benchmark cases include:

* Variable renaming
* Logging additions
* Type hints
* Docstring updates
* Comment additions
* Import reordering
* Helper extraction

These clean cases are intentionally included to measure false positives.

---

# Evaluation Metrics

The benchmark reports the following metrics.

## Recall

Measures how many real bugs were successfully detected.

```
Recall = True Positives / (True Positives + False Negatives)
```

Higher recall means fewer bugs are missed.

---

## Precision

Measures how many reported issues were actually correct.

```
Precision = True Positives / (True Positives + False Positives)
```

Higher precision means fewer false alarms.

---

## False Positive Rate

Measures how often the reviewer reports problems in clean code.

```
False Positive Rate =
False Positive Cases / Total Clean Cases
```

A lower value indicates the reviewer avoids unnecessary warnings.

---

# Running the Benchmark

Execute the benchmark from the project root.

```bash
python benchmark/run_benchmark.py
```

The benchmark will:

1. Run the reviewer on every benchmark case.
2. Compare predictions against the ground truth.
3. Compute evaluation metrics.
4. Generate a machine-readable results file.

Example output:

```text
Buggy cases: 13/14 caught (Recall = 93%)
Clean cases: 1/7 false alarm (False Positive Rate = 14%)

Precision: 93%
Recall: 93%
```

Detailed results are also written to:

```text
benchmark/results.json
```

---

# Benchmark Philosophy

The benchmark focuses on realistic software engineering mistakes rather than synthetic or trivial examples.

The dataset emphasizes defects that commonly appear during code review, including security issues, logic errors, resource management problems, and reliability bugs.

Similarly, the clean cases are intentionally realistic refactors rather than obvious no-op edits. This helps evaluate whether the reviewer can distinguish genuine defects from safe code changes.

---

# Current Limitations

The benchmark is intentionally focused and continues to evolve.

Current limitations include:

* Python-focused dataset
* Limited number of benchmark cases
* Primarily single-language evaluation
* No cross-language benchmark yet

These limitations are documented so future improvements can be measured transparently.

---

# Future Work

Planned improvements include:

* Larger benchmark dataset (30–50+ cases)
* Multi-hunk pull request benchmarks
* Harder clean refactoring scenarios
* JavaScript and TypeScript benchmark support
* Category-wise precision and recall reports
* Automated benchmark generation tools
* Continuous benchmark execution through GitHub Actions

---

# Reproducibility

All benchmark cases, labels, evaluation scripts, and reported metrics are included in this repository so that results can be reproduced by anyone using the same model and configuration.

The goal of this benchmark is not to claim perfect accuracy, but to provide a transparent, repeatable method for evaluating improvements to the reviewer over time.
