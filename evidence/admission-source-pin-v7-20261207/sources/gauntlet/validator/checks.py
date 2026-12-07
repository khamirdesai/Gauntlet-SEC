"""Added-line coverage (G7) and leak detection (G8)."""
from __future__ import annotations

import ast
import html
import re
from collections.abc import Iterable, Mapping
from pathlib import Path

from gauntlet.analyzer.detect import is_excluded, is_test_path
from gauntlet.models import CoverageReport
from gauntlet.validator.gates import LeakReport
from gauntlet.validator.patching import added_text

TEXT_SUFFIXES = {".py", ".md", ".rst", ".txt", ".toml", ".cfg", ".ini", ".json", ".yaml", ".yml", ".html", ".j2"}
MIN_LITERAL = 10  # prose-like literals; shaped literals (hosts, IPs, URLs, paths) are checked at any length >= 4
MIN_SOLUTION_LINE = 30
API_LINE_PREFIXES = ("def ", "async def ", "class ", "@", "import ", "from ", "#")
SHAPED = re.compile(r"^(?:[a-z][a-z0-9+.-]*://\S+|\[?[0-9a-fA-F:.]*[.:][0-9a-fA-F:.]*\]?|/\S+|[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+"
                    r"|[\w.-]+(?:/[\w.-]+)+/?)$")  # URL, IP, absolute path, host/file name, relative path

# Coverage settings Gauntlet controls: nothing excluded or omitted, so `# pragma: no cover` or a repository's
# own coverage configuration cannot hide added lines from G7.
COVERAGE_RC = """[run]
branch = False
omit =

[report]
exclude_lines =
    __gauntlet_never_matches__
"""


# --------------------------------------------------------------------------------------------
# G7
# --------------------------------------------------------------------------------------------


def source_lines(added: dict[str, list[int]]) -> dict[str, list[int]]:
    """Only implementation files count for coverage: .py files that are not tests."""
    return {f: lines for f, lines in added.items() if f.endswith(".py") and not is_test_path(Path(f))}


def statement_starts(source: str) -> dict[int, int]:
    """Line -> first line of the innermost statement containing it (multi-line statements map to their start)."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    spans: list[tuple[int, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.stmt) and not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            spans.append((node.lineno, node.end_lineno or node.lineno))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            header_end = node.body[0].lineno - 1 if node.body else node.lineno
            first = min([d.lineno for d in node.decorator_list] + [node.lineno])
            spans.append((first, max(header_end, node.lineno)))
    mapping: dict[int, int] = {}
    for start, end in sorted(spans, key=lambda s: s[1] - s[0], reverse=True):  # inner spans overwrite outer ones
        for line in range(start, end + 1):
            mapping[line] = start
    return mapping


def coverage_report(coverage_json: dict, added: dict[str, list[int]], sources: dict[str, str]) -> CoverageReport:
    """Executed share of the statements the reference adds or changes.

    Every added line is attributed to the statement containing it, so a continuation line of a multi-line
    statement counts that statement. Blank lines, comments and docstrings are not statements. A file the run
    never imported counts every added statement as uncovered.
    """
    files = coverage_json.get("files", {})
    total = covered = 0
    uncovered: dict[str, list[int]] = {}
    for rel, lines in sorted(source_lines(added).items()):
        starts = statement_starts(sources.get(rel, ""))
        entry = next((v for k, v in files.items() if k == rel or k.endswith("/" + rel)), None)
        executed = set(entry.get("executed_lines", [])) if entry else set()
        measured = executed | set(entry.get("missing_lines", [])) if entry else set()
        statements = set()
        for line in lines:
            start = starts.get(line, line)
            if start in measured or (entry is None and line in starts):
                statements.add(start)
        total += len(statements)
        covered += len(statements & executed)
        missing = sorted(statements - executed)
        if missing:
            uncovered[rel] = missing
    return CoverageReport(added_lines=total, covered_lines=covered, uncovered=uncovered)


def file_ratio(report: CoverageReport, added: dict[str, list[int]], sources: dict[str, str], rel: str,
               coverage_json: dict) -> tuple[int, int]:
    """(covered, total) statements for one file, using the same rules as coverage_report."""
    single = coverage_report(coverage_json, {rel: added.get(rel, [])}, sources)
    return single.covered_lines, single.added_lines


# --------------------------------------------------------------------------------------------
# G8
# --------------------------------------------------------------------------------------------


def _tree_text(root: Path | None) -> str:
    if root is None:
        return ""
    chunks = []
    for path in sorted(Path(root).rglob("*")):
        rel = path.relative_to(root)
        if path.is_file() and path.suffix in TEXT_SUFFIXES and not is_excluded(rel):
            chunks.append(path.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(chunks)


def normalise(text: str) -> str:
    """Undo markdown escapes and HTML entities, collapse whitespace (so `a\\_b` or `a  b` still match)."""
    text = html.unescape(text)
    text = re.sub(r"\\([\\`*_{}\[\]()#+\-.!|>])", r"\1", text)
    return re.sub(r"\s+", " ", text)


def string_literals(source: str) -> set[str]:
    """Hidden-test data: str and bytes constants that are prose-like (>= 10 chars and not a single plain word such
    as "overwritten") or shaped (host, IP, URL, path, file name)."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return set()
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)):
            value = node.value.decode("utf-8", "replace") if isinstance(node.value, bytes) else node.value
            value = value.strip()
            if len(value) >= 4 and SHAPED.match(value):
                out.add(value)
            elif len(value) >= MIN_LITERAL and not value.isalpha():  # a single plain word is vocabulary (D47)
                out.add(value)
    return out


def signature_lines(sources: Iterable[str]) -> set[str]:
    """Normalised text of every line that belongs to a function or class header (a multi-line `def` signature
    included): the API, which the instruction must be allowed to show, never the solution."""
    out: set[str] = set()
    for source in sources:
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        lines = source.splitlines()
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
                for number in range(node.lineno, node.body[0].lineno):
                    if 0 < number <= len(lines):
                        out.add(normalise(lines[number - 1].strip()))
    return out


def string_constants(sources: Iterable[str]) -> list[str]:
    """Every string constant (docstrings, messages) in the given sources."""
    out = []
    for source in sources:
        try:
            out += [n.value for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        except SyntaxError:
            continue
    return out


def check_leaks(instruction: str, hidden_sources: Iterable[str], reference_patches: Iterable[str],
                base_tree: Path | None, *, allow: Iterable[str] = (), requirements: Iterable[str] = (),
                reference_sources: Mapping[str, str] | None = None, contract_text: Iterable[str] = ()) -> LeakReport:
    """G8: hidden-test literals and reference code must not appear in what the agent sees (the instruction).

    - A hidden-test literal in the instruction is a leak unless it appears verbatim in the reference code, in
      the base repository, in a stated security requirement (D4), or in `allow` (contract names plus the task's
      declared spec literals). Example values the instruction gives must differ from test inputs.
    - A reference line (>= 30 chars after whitespace normalisation; not a def/class/import/decorator/comment line;
      not inside a docstring or other string; not already in the base repository) found in the instruction is a
      leak of the solution. Both references are checked.
    Matching normalises markdown escapes, HTML entities and whitespace on both sides.
    """
    base_text = _tree_text(base_tree)
    patches = list(reference_patches)
    solution_text = "\n".join(line for patch in patches for line in added_text(patch))
    allowed = set(allow)
    stated = "\n".join(list(requirements) + list(contract_text))  # D4 sentences and the template's contract API
    shown = normalise(instruction)
    literals: set[str] = set()
    for source in hidden_sources:
        literals |= string_literals(source)

    def specified(lit: str) -> bool:
        return lit in solution_text or lit in base_text or lit in allowed or lit in stated

    leaked_literals = sorted(lit for lit in literals if normalise(lit) in shown and not specified(lit))
    in_strings = [normalise(s) for s in string_constants((reference_sources or {}).values())]
    api_lines = signature_lines((reference_sources or {}).values())
    contract_norm = normalise("\n".join(contract_text))
    base_norm = normalise(base_text)
    candidates = set()
    for line in (line for patch in patches for line in added_text(patch)):
        text = normalise(line.strip())
        if len(text) < MIN_SOLUTION_LINE or text.startswith(API_LINE_PREFIXES) or text.startswith(('"""', "'''")):
            continue
        if text in base_norm or text in api_lines or (contract_norm and text in contract_norm) \
                or any(text in s for s in in_strings):
            continue
        candidates.add(text)
    leaked_lines = sorted(c for c in candidates if c in shown)
    return LeakReport(literals=leaked_literals, solution_lines=leaked_lines, checked_literals=len(literals),
                      checked_lines=len(candidates))
