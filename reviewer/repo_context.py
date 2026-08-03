"""
Multi-file context assembly: given a changed function, find related code
elsewhere in the repo — definitions of functions it calls (callees), and
other places in the codebase that call it (callers).

This is what lets the reviewer catch bugs that are invisible from a single
file, e.g. "you changed this function's return type, but a caller two
files away still expects the old one."

Scope/limits (documented honestly rather than pretended away):
  - Python only (uses the `ast` module, same as reviewer/context.py)
  - Static, name-based matching — a call to `foo()` is matched to any
    function named `foo` in the repo, regardless of which module it was
    actually imported from. This can produce false matches in codebases
    with duplicate function names, but is a reasonable approximation for
    small-to-medium repos without building a full import resolver.
  - Results are capped (max callees/callers) to keep prompts small.
"""

import ast
import os
from dataclasses import dataclass

MAX_CALLEES = 3
MAX_CALLERS = 3
MAX_FILES_SCANNED = 500  # safety cap for very large repos


@dataclass
class FunctionDef:
    name: str
    file_path: str        # relative to repo root
    start_line: int
    end_line: int
    source: str


@dataclass
class CallSite:
    caller_name: str       # the function this call happens inside
    file_path: str
    line_no: int
    snippet: str           # a few lines of surrounding context


def _iter_python_files(repo_path: str):
    count = 0
    for root, dirs, files in os.walk(repo_path):
        # skip common noise directories
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", "venv", ".venv", "node_modules")]
        for fname in files:
            if fname.endswith(".py"):
                yield os.path.join(root, fname)
                count += 1
                if count >= MAX_FILES_SCANNED:
                    return


def build_repo_index(repo_path: str) -> dict[str, list[FunctionDef]]:
    """
    Scans every .py file in repo_path and returns a map of
    function_name -> list of FunctionDef (there can be multiple functions
    with the same name in different files/classes).
    """
    index: dict[str, list[FunctionDef]] = {}

    for full_path in _iter_python_files(repo_path):
        rel_path = os.path.relpath(full_path, repo_path)
        try:
            with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                source = f.read()
            tree = ast.parse(source)
        except (SyntaxError, UnicodeDecodeError):
            continue

        lines = source.splitlines()

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                start = node.lineno
                end = getattr(node, "end_lineno", start)
                snippet = "\n".join(lines[start - 1 : end])
                index.setdefault(node.name, []).append(
                    FunctionDef(
                        name=node.name,
                        file_path=rel_path,
                        start_line=start,
                        end_line=end,
                        source=snippet,
                    )
                )

    return index


def find_callee_names(function_source: str) -> set[str]:
    """Returns the names of functions called within the given function body."""
    try:
        tree = ast.parse(function_source)
    except SyntaxError:
        return set()

    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                names.add(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                names.add(node.func.attr)
    return names


def get_callee_definitions(
    function_source: str,
    repo_index: dict[str, list[FunctionDef]],
    exclude_file: str,
) -> list[FunctionDef]:
    """Finds definitions (elsewhere in the repo) of functions called within
    the given function body."""
    callee_names = find_callee_names(function_source)
    results: list[FunctionDef] = []

    for name in callee_names:
        for fn_def in repo_index.get(name, []):
            if fn_def.file_path != exclude_file or True:
                # Include same-file helpers too, since the caller only sees
                # the single changed function's snippet, not the rest of
                # the file — a helper defined nearby is otherwise invisible.
                results.append(fn_def)
        if len(results) >= MAX_CALLEES:
            break

    return results[:MAX_CALLEES]


def find_callers(
    repo_path: str,
    function_name: str,
    repo_index: dict[str, list[FunctionDef]],
    exclude_file: str,
) -> list[CallSite]:
    """
    Finds other functions in the repo that call `function_name`, and
    returns a few lines of context around each call site.
    """
    call_sites: list[CallSite] = []

    for full_path in _iter_python_files(repo_path):
        rel_path = os.path.relpath(full_path, repo_path)
        try:
            with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                source = f.read()
            tree = ast.parse(source)
        except (SyntaxError, UnicodeDecodeError):
            continue

        lines = source.splitlines()

        class Visitor(ast.NodeVisitor):
            def __init__(self):
                self.current_function = None

            def visit_FunctionDef(self, node):
                prev = self.current_function
                self.current_function = node.name
                self.generic_visit(node)
                self.current_function = prev

            visit_AsyncFunctionDef = visit_FunctionDef

            def visit_Call(self, node):
                called_name = None
                if isinstance(node.func, ast.Name):
                    called_name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    called_name = node.func.attr

                if called_name == function_name:
                    # skip self-recursive calls found while scanning the
                    # same function that was changed
                    if not (rel_path == exclude_file and self.current_function == function_name):
                        line_no = node.lineno
                        start = max(0, line_no - 2)
                        end = min(len(lines), line_no + 1)
                        snippet = "\n".join(lines[start:end])
                        call_sites.append(
                            CallSite(
                                caller_name=self.current_function or "(module level)",
                                file_path=rel_path,
                                line_no=line_no,
                                snippet=snippet,
                            )
                        )
                self.generic_visit(node)

        Visitor().visit(tree)

        if len(call_sites) >= MAX_CALLERS:
            break

    return call_sites[:MAX_CALLERS]
