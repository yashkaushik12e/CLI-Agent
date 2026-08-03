"""
Orchestrates the full pipeline:
  diff text -> parsed hunks -> context assembly -> LLM review -> comments

This is the main module the CLI (and later the benchmark runner) calls into.
"""

import os

from reviewer.context import build_context_for_hunk
from reviewer.diff_parser import ChangedHunk, get_current_diff, parse_diff
from reviewer.llm_client import review_hunk
from reviewer.repo_context import (
    build_repo_index,
    get_callee_definitions,
    find_callers,
)
from reviewer.schema import ReviewComment


def _hunk_to_diff_snippet(hunk: ChangedHunk) -> str:
    """Reconstructs a small readable diff snippet for a single hunk.

    Deliberately does NOT include real file line numbers here — the model
    is instructed to use line numbers from the separately-numbered
    function snippet instead, to avoid mixing two numbering systems.
    """
    lines = ["@@ diff (for context only, ignore any line numbers here) @@"]
    lines += [f"-{l}" for l in hunk.removed_lines]
    lines += [f"+{l}" for l in hunk.added_lines]
    return "\n".join(lines)


def _format_related_context(callees, callers) -> str | None:
    """Builds a human-readable block describing cross-file related code,
    or None if there's nothing relevant to show."""
    if not callees and not callers:
        return None

    parts = []

    if callees:
        parts.append("Definitions of functions called within the changed function:")
        for fn in callees:
            parts.append(f"\n--- {fn.name} (from {fn.file_path}) ---\n{fn.source}")

    if callers:
        parts.append("\nOther places in the codebase that call the changed function:")
        for site in callers:
            parts.append(
                f"\n--- called from {site.caller_name}() in {site.file_path}, near line {site.line_no} ---\n{site.snippet}"
            )

    return "\n".join(parts)


def review_repo(repo_path: str = ".") -> list[ReviewComment]:
    """Runs the full pipeline against the current uncommitted diff in repo_path."""
    diff_text = get_current_diff(repo_path)
    if not diff_text.strip():
        print("No changes detected (git diff is empty).")
        return []

    hunks = parse_diff(diff_text)
    return review_hunks(hunks, repo_path)


def review_hunks(
    hunks: list[ChangedHunk],
    repo_path: str = ".",
    use_multi_file_context: bool = True,
) -> list[ReviewComment]:
    """Runs context assembly + LLM review for an explicit list of hunks.

    Split out from review_repo so the benchmark runner can feed in hunks
    from arbitrary diffs (not just the live repo's git diff).

    use_multi_file_context: when True, also scans the rest of the repo for
    callee definitions and caller sites of the changed function. Costs
    extra time on large repos (one full-repo scan up front), so it can be
    disabled for single-file/synthetic benchmark cases where there's
    nothing else in the repo to find anyway.
    """
    all_comments: list[ReviewComment] = []

    repo_index = build_repo_index(repo_path) if use_multi_file_context else {}

    for hunk in hunks:
        full_path = os.path.join(repo_path, hunk.file_path)
        if not os.path.exists(full_path):
            continue

        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
            file_source = f.read()

        context = build_context_for_hunk(hunk, file_source)

        if context:
            enclosing_source = context.enclosing_source
        else:
            # fall back to just the raw added lines if we can't find a
            # containing function (e.g. module-level change)
            enclosing_source = "\n".join(hunk.added_lines)

        related_context = None
        if use_multi_file_context and context:
            callees = get_callee_definitions(
                enclosing_source, repo_index, exclude_file=hunk.file_path
            )
            callers = find_callers(
                repo_path, context.enclosing_name.split(".")[-1], repo_index,
                exclude_file=hunk.file_path,
            )
            related_context = _format_related_context(callees, callers)

        diff_snippet = _hunk_to_diff_snippet(hunk)

        comments = review_hunk(
            file_path=hunk.file_path,
            enclosing_function_source=enclosing_source,
            diff_snippet=diff_snippet,
            related_context=related_context,
        )

        # The model is shown only the enclosing function/snippet, so the
        # "line" it returns is relative to that snippet (starting at 1),
        # not the real file. Offset it back to a real file line number.
        offset = (context.enclosing_start_line - 1) if context else (hunk.start_line - 1)
        for c in comments:
            c.line = offset + c.line

        all_comments.extend(comments)

    return all_comments
