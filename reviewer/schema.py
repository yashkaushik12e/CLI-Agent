"""
Shared data structures for review output. Keeping this in one place means
the LLM prompt, the parser, and the benchmark scorer all agree on the same
shape.
"""

from dataclasses import dataclass
from typing import Literal

Severity = Literal["high", "medium", "low"]
Category = Literal["bug", "security", "style"]


@dataclass
class ReviewComment:
    file: str
    line: int
    severity: Severity
    category: Category
    comment: str

    @staticmethod
    def from_dict(d: dict, file: str) -> "ReviewComment":
        return ReviewComment(
            file=file,
            line=int(d["line"]),
            severity=d.get("severity", "medium"),
            category=d.get("category", "bug"),
            comment=d["comment"],
        )


# JSON schema description injected into the LLM prompt so it knows the
# exact shape we expect back.
COMMENT_JSON_SCHEMA = """
Respond ONLY with a JSON array (no prose, no markdown fences) in this shape:
[
  {"line": <int>, "severity": "high" | "medium" | "low", "category": "bug" | "security" | "style", "comment": "<short explanation>"}
]
IMPORTANT: "line" must be the line number counting from 1 at the top of the
function snippet shown above (not the diff, not the whole file).
If there are no issues, respond with an empty array: []
"""
