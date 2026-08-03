"""
Usage:
    python cli.py <path-to-repo>

Runs the reviewer against the current uncommitted `git diff` in the given
repo and prints results to stdout.
"""

import sys

from reviewer.review import review_repo


def main():
    repo_path = sys.argv[1] if len(sys.argv) > 1 else "."

    comments = review_repo(repo_path)

    if not comments:
        print("No issues found (or no changes to review).")
        return

    for c in sorted(comments, key=lambda c: (c.file, c.line)):
        print(f"[{c.severity.upper():6}] {c.file}:{c.line} ({c.category}) - {c.comment}")


if __name__ == "__main__":
    main()
