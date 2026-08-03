"""
Context assembly: given a changed hunk, find the full enclosing function
(or class) in the CURRENT version of the file, so the LLM sees the whole
picture rather than just 2-3 changed lines.

Starts with Python's built-in `ast` module since it needs zero extra
dependencies. Swap in tree-sitter later if you need multi-language support.
"""

import ast
from dataclasses import dataclass

from reviewer.diff_parser import ChangedHunk


@dataclass
class HunkContext:
    hunk: ChangedHunk
    enclosing_name: str        # e.g. "delete_user" or "UserService.delete"
    enclosing_source: str      # full source code of that function/class
    enclosing_start_line: int


def _get_enclosing_functions(file_source: str) -> list[tuple[int, int, str, str]]:
    """
    Parses a Python file and returns a list of
    (start_line, end_line, qualified_name, source_snippet) for every
    function/method defined in it.
    """
    tree = ast.parse(file_source)
    lines = file_source.splitlines()
    results = []

    class Visitor(ast.NodeVisitor):
        def __init__(self):
            self.class_stack: list[str] = []

        def visit_ClassDef(self, node: ast.ClassDef):
            self.class_stack.append(node.name)
            self.generic_visit(node)
            self.class_stack.pop()

        def visit_FunctionDef(self, node: ast.FunctionDef):
            self._record(node)
            self.generic_visit(node)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
            self._record(node)
            self.generic_visit(node)

        def _record(self, node):
            qualified_name = (
                ".".join(self.class_stack + [node.name])
                if self.class_stack
                else node.name
            )
            start = node.lineno
            end = getattr(node, "end_lineno", start)
            snippet = "\n".join(lines[start - 1 : end])
            results.append((start, end, qualified_name, snippet))

    Visitor().visit(tree)
    return results


def build_context_for_hunk(hunk: ChangedHunk, file_source: str) -> HunkContext | None:
    """
    Finds the smallest enclosing function/method that contains the hunk's
    changed lines, and returns it as context for the LLM.

    Returns None if no enclosing function is found (e.g. change is at
    module level, or the file isn't valid Python).
    """
    try:
        functions = _get_enclosing_functions(file_source)
    except SyntaxError:
        return None

    candidates = [
        (start, end, name, src)
        for (start, end, name, src) in functions
        if any(start <= ln <= end for ln in hunk.changed_line_numbers)
    ]

    if not candidates:
        return None

    # smallest enclosing range = most specific function (handles nested defs)
    start, end, name, src = min(candidates, key=lambda c: c[1] - c[0])

    return HunkContext(
        hunk=hunk,
        enclosing_name=name,
        enclosing_source=src,
        enclosing_start_line=start,
    )
