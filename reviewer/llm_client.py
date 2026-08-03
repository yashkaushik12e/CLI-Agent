"""
Thin wrapper around OpenRouter's API (OpenAI-compatible format), so you can
use free-tier models without an Anthropic billing account.

OpenRouter's free model lineup rotates frequently (providers add/remove
them without notice), so the model ID is read from .env rather than
hardcoded here. Check https://openrouter.ai/models (filter: free) and set
OPENROUTER_MODEL in your .env to whatever's currently live.
"""

import json
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

from reviewer.schema import COMMENT_JSON_SCHEMA, ReviewComment

# Load .env relative to the project root, not the caller's CWD — otherwise
# running the CLI from another directory (the normal use case) silently
# fails to find the API key.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=_PROJECT_ROOT / ".env")

_API_KEY = os.environ.get("OPENROUTER_API_KEY")
_MODEL = os.environ.get("OPENROUTER_MODEL", "openai/gpt-oss-120b:free")

_OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# Free-tier models are shared across everyone using OpenRouter, so they
# hit transient capacity limits often. Retry with backoff instead of
# failing the whole benchmark run on one flaky call.
_MAX_RETRIES = 4
_RETRY_BACKOFF_SECONDS = 8

SYSTEM_PROMPT = """You are a meticulous senior code reviewer. You review a \
code change (a diff) in the context of its enclosing function, and \
sometimes related code from elsewhere in the codebase (callee definitions, \
caller sites). Identify real bugs, security issues, or clear style \
problems introduced by the change. When related context from other files \
is provided, use it to catch issues that only become visible across files \
— for example, a function whose behavior changed while a caller elsewhere \
still assumes the old behavior. Do not comment on pre-existing code that \
wasn't touched by the diff unless the change makes an existing issue \
newly reachable. Be precise and avoid speculative or low-confidence \
comments."""


def _number_lines(source: str) -> str:
    """Prefixes each line with its 1-based line number, e.g. '1: def foo():'.

    Showing pre-numbered lines is far more reliable than asking a model to
    count lines itself, especially smaller/free models.
    """
    lines = source.splitlines()
    width = len(str(len(lines)))
    return "\n".join(f"{str(i).rjust(width)}: {line}" for i, line in enumerate(lines, start=1))


def review_hunk(
    file_path: str,
    enclosing_function_source: str,
    diff_snippet: str,
    related_context: str | None = None,
) -> list[ReviewComment]:
    """
    Sends one hunk (plus its enclosing function for context, and optionally
    related code from elsewhere in the repo) to the model via OpenRouter
    and returns parsed, structured review comments.
    """
    if not _API_KEY:
        raise RuntimeError(
            "OPENROUTER_API_KEY not found. Check that .env exists in the "
            "project root and contains a real key (not the placeholder)."
        )

    numbered_source = _number_lines(enclosing_function_source)

    related_block = ""
    if related_context:
        related_block = f"""
Additional context from elsewhere in the codebase (for reference only —
line numbers in this section are NOT part of the numbering to use in your
answer; always use the numbered lines above instead):

{related_context}
"""

    user_prompt = f"""File: {file_path}

Here is the full function this change belongs to, with line numbers added
for reference (these are NOT part of the actual code):

```
{numbered_source}
```
{related_block}
Here is what changed, shown as a diff for context only. Do NOT use any
line numbers mentioned in this diff section — always use the numbered
lines shown above instead:

```
{diff_snippet}
```

{COMMENT_JSON_SCHEMA}
"""

    last_error = None
    last_error_was_json_only = False

    for attempt in range(1, _MAX_RETRIES + 1):
        response = requests.post(
            _OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": _MODEL,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
            },
            timeout=60,
        )

        # Auth errors won't fix themselves on retry — fail immediately with
        # a clear message instead of burning through retries and time.
        if response.status_code in (401, 403):
            raise RuntimeError(
                f"OpenRouter authentication error ({response.status_code}): "
                f"{response.text}\nCheck OPENROUTER_API_KEY in your .env is "
                f"correct and not expired."
            )

        if response.status_code == 200:
            data = response.json()
            if "choices" in data:
                raw_text = data["choices"][0]["message"]["content"]
                comments = _try_parse_comments(raw_text)
                if comments is not None:
                    for c in comments:
                        c.file = file_path
                    return comments
                last_error = f"Malformed JSON in model response: {raw_text[:200]}"
                last_error_was_json_only = True
            else:
                last_error = f"Response missing 'choices': {data}"
                last_error_was_json_only = False
        else:
            last_error = f"HTTP {response.status_code}: {response.text}"
            last_error_was_json_only = False

        # Transient capacity/rate-limit errors and occasional malformed
        # JSON are common on free models. Back off and retry rather than
        # failing the whole benchmark run on one flaky call.
        is_last_attempt = attempt == _MAX_RETRIES
        if not is_last_attempt:
            wait = _RETRY_BACKOFF_SECONDS * attempt
            print(
                f"  [retry {attempt}/{_MAX_RETRIES}] {file_path}: "
                f"{last_error[:120]}... retrying in {wait}s"
            )
            time.sleep(wait)

    if last_error_was_json_only:
        # The model responded successfully every time but couldn't format
        # valid JSON — likely a formatting quirk of this model rather than
        # a real outage. Soft-fail so one flaky hunk doesn't kill an entire
        # benchmark run; the miss is still visible as 0 comments for this hunk.
        print(
            f"  [warn] {file_path}: model never returned valid JSON after "
            f"{_MAX_RETRIES} attempts. Treating as no comments for this hunk."
        )
        return []

    raise RuntimeError(
        f"OpenRouter call failed after {_MAX_RETRIES} attempts for {file_path}.\n"
        f"Last error: {last_error}\n"
        f"If this keeps happening, the free model '{_MODEL}' may be "
        f"overloaded or delisted — check https://openrouter.ai/models "
        f"and try a different :free model in your .env"
    )


def _try_parse_comments(raw_text: str) -> list[ReviewComment] | None:
    """Attempts to parse the model's JSON response. Returns None (not an
    empty list) on failure, so callers can distinguish 'parsing failed,
    should retry' from 'parsed fine, model found zero issues'."""
    cleaned = (
        raw_text.strip()
        .removeprefix("```json")
        .removeprefix("```")
        .removesuffix("```")
        .strip()
    )
    try:
        items = json.loads(cleaned)
    except json.JSONDecodeError:
        return None

    try:
        return [ReviewComment.from_dict(item, file="") for item in items]
    except (KeyError, TypeError):
        return None
