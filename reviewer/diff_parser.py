"""
Parses raw `git diff` output into structured Python objects.

Why this exists: an LLM (or any downstream code) shouldn't have to deal
with raw diff text. We want a clean list of "what changed, in which file,
at which lines" so the rest of the pipeline can reason about it.
"""

import subprocess
from dataclasses import dataclass, field
from unidiff import PatchSet


@dataclass
class ChangedHunk:
    """One contiguous block of changes within a file."""
    file_path: str
    start_line: int          # first line number in the NEW file this hunk touches
    added_lines: list[str] = field(default_factory=list)
    removed_lines: list[str] = field(default_factory=list)
    # line numbers (in the new file) that were actually added/changed
    changed_line_numbers: list[int] = field(default_factory=list)


def get_current_diff(repo_path: str = ".") -> str:
    """Runs `git diff` in the given repo and returns the raw text output."""
    result = subprocess.run(
        ["git", "diff"],
        cwd=repo_path,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


def get_pr_diff(repo_path: str, base_ref: str) -> str:
    """
    Runs `git diff <base_ref>...HEAD`, i.e. the diff between a PR's base
    branch and the current checked-out commit. Used in the GitHub Action
    context, where there's no uncommitted working-tree diff to look at —
    the PR's actual changes are already committed.

    Requires the base branch to be fetched (actions/checkout with
    fetch-depth: 0, or an explicit `git fetch origin <base_ref>`).
    """
    result = subprocess.run(
        ["git", "diff", f"origin/{base_ref}...HEAD"],
        cwd=repo_path,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


def parse_diff(diff_text: str) -> list[ChangedHunk]:
    """
    Parses raw diff text into a list of ChangedHunk objects.

    Uses `unidiff` under the hood rather than hand-rolled regex parsing,
    since diff format has edge cases (renames, binary files, no-newline
    markers) that are easy to get wrong.
    """
    patch_set = PatchSet(diff_text)
    hunks: list[ChangedHunk] = []

    for patched_file in patch_set:
        if patched_file.is_removed_file:
            continue  # nothing to review in a deleted file

        file_path = patched_file.path

        for hunk in patched_file:
            added_lines = []
            changed_line_numbers = []

            for line in hunk:
                if line.is_added:
                    added_lines.append(line.value.rstrip("\n"))
                    if line.target_line_no is not None:
                        changed_line_numbers.append(line.target_line_no)

            removed_lines = [
                line.value.rstrip("\n") for line in hunk if line.is_removed
            ]

            # Pure deletions (nothing added back in) have no added-line
            # numbers to anchor on. Fall back to the hunk's position in the
            # resulting file, so context lookup still has something to
            # match against instead of silently losing the hunk.
            if not changed_line_numbers and (added_lines or removed_lines):
                changed_line_numbers = [hunk.target_start]

            if added_lines or removed_lines:
                hunks.append(
                    ChangedHunk(
                        file_path=file_path,
                        start_line=hunk.target_start,
                        added_lines=added_lines,
                        removed_lines=removed_lines,
                        changed_line_numbers=changed_line_numbers,
                    )
                )

    return hunks


if __name__ == "__main__":
    # quick manual test: run `python -m reviewer.diff_parser` inside any
    # git repo with uncommitted changes
    diff = get_current_diff()
    for h in parse_diff(diff):
        print(f"{h.file_path} @ line {h.start_line}: +{len(h.added_lines)} -{len(h.removed_lines)}")
