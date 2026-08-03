"""
Entry point for the GitHub Action. Reads PR context from GitHub Actions'
standard environment variables, runs the reviewer against the PR's diff,
and posts a single summary comment on the PR.

Posts via the "issue comment" endpoint (POST /repos/{owner}/{repo}/issues/{number}/comments)
rather than the inline "review comment" endpoint, since inline comments
require calculating diff positions (not just line numbers) which is
finicky and error-prone. A clear single summary comment is simpler,
robust, and still genuinely useful.

Required environment variables (all provided automatically by GitHub
Actions except OPENROUTER_API_KEY, which must be set as a repo secret):
    GITHUB_TOKEN        - provided automatically
    GITHUB_REPOSITORY   - "owner/repo", provided automatically
    GITHUB_EVENT_PATH   - path to the PR event JSON, provided automatically
    GITHUB_BASE_REF     - the PR's base branch name, provided automatically
    OPENROUTER_API_KEY  - must be set as a repo secret and passed in
    OPENROUTER_MODEL    - optional, defaults to the value in reviewer/llm_client.py
"""

import json
import os
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from reviewer.diff_parser import get_pr_diff, parse_diff
from reviewer.review import review_hunks


def _get_pr_number() -> int | None:
    event_path = os.environ.get("GITHUB_EVENT_PATH")
    if not event_path or not os.path.exists(event_path):
        return None
    with open(event_path) as f:
        event = json.load(f)
    pr = event.get("pull_request")
    return pr["number"] if pr else None


def _format_comment_body(comments) -> str:
    if not comments:
        return "**AI Code Reviewer**: No issues found in this PR. ✅"

    lines = ["**AI Code Reviewer** found the following:\n"]
    severity_emoji = {"high": "🔴", "medium": "🟡", "low": "🔵"}

    for c in sorted(comments, key=lambda c: (c.file, c.line)):
        emoji = severity_emoji.get(c.severity, "⚪")
        lines.append(f"{emoji} **{c.file}:{c.line}** ({c.category}) — {c.comment}")

    lines.append(
        "\n<sub>This is an automated review from a free-tier model and may "
        "occasionally miss issues or be mistaken. Use judgment.</sub>"
    )
    return "\n".join(lines)


def main():
    repo_path = os.environ.get("GITHUB_WORKSPACE", ".")
    base_ref = os.environ.get("GITHUB_BASE_REF")
    token = os.environ.get("GITHUB_TOKEN")
    repository = os.environ.get("GITHUB_REPOSITORY")

    if not base_ref:
        print("GITHUB_BASE_REF not set — this action is meant to run on pull_request events.")
        sys.exit(1)

    diff_text = get_pr_diff(repo_path, base_ref)
    if not diff_text.strip():
        print("No diff detected between base and HEAD, nothing to review.")
        return

    hunks = parse_diff(diff_text)
    comments = review_hunks(hunks, repo_path=repo_path, use_multi_file_context=True)

    body = _format_comment_body(comments)
    print(body)  # always visible in the Action log, even if posting fails

    pr_number = _get_pr_number()
    if not (token and repository and pr_number):
        print("\nMissing GITHUB_TOKEN/GITHUB_REPOSITORY/PR number — skipping comment post "
              "(this is expected when testing locally, not in an actual PR run).")
        return

    url = f"https://api.github.com/repos/{repository}/issues/{pr_number}/comments"
    response = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
        },
        json={"body": body},
        timeout=30,
    )
    if response.status_code >= 300:
        print(f"Failed to post PR comment: {response.status_code} {response.text}")
        sys.exit(1)
    print("\nPosted review comment to PR.")


if __name__ == "__main__":
    main()
