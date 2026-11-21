"""Static scan: internal import graph, template signal hits, affordances and style samples.

Signals come from `signals:` in docs/TEMPLATES.yaml. Import signals match a module or any submodule
(`urllib` matches `urllib.request`). Call signals use a small grammar so the YAML stays readable:

| Signal form        | Example          | Matches                                                        |
|--------------------|------------------|----------------------------------------------------------------|
| `@obj.attr`        | `@app.route`     | a decorator whose last attribute is `attr` (`@bp.route` too)   |
| `name(`            | `urlopen(`       | a call whose resolved name ends with `name`                    |
| `.name(`           | `.format(`       | a method call `<anything>.name(...)`                           |
| `kw=value`         | `shell=True`     | a call with that keyword argument                              |
| words with a space | `pip install`    | a string literal (or list of string literals) containing them  |
| UPPERCASE          | `DELETE`         | the SQL keyword in a string literal                            |
| `a.b`              | `subprocess.run` | the resolved call name, or the call text (`logger.info`)       |
| `identifier`       | `rmtree`, `token`| a call or function definition whose name contains it as a word |

Touchpoints of a file = number of internal modules connected to it by imports, in either direction.
"""
from __future__ import annotations

import ast
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from gauntlet.analyzer.detect import is_excluded, is_test_path
from gauntlet.models import Affordance, Catalogue, StyleSample

MODULE = "<module>"


@dataclass(frozen=True)
class CallSignal:
    raw: str
    form: str  # decorator | callname | method | keyword | phrase | sql | dotted | identifier
    key: str
    value: str = ""


def compile_call_signal(signal: str) -> CallSignal:
    s = signal.strip()
    if s.startswith("@"):
        return CallSignal(s, "decorator", s[1:].split(".")[-1])
    if s.endswith("("):
        body = s[:-1]
        return CallSignal(s, "method", body[1:]) if body.startswith(".") else CallSignal(s, "callname", body)
    if "=" in s:
        key, value = s.split("=", 1)
        return CallSignal(s, "keyword", key.strip(), value.strip())
    if " " in s:
        return CallSignal(s, "phrase", s)
    if s.isupper():
        return CallSignal(s, "sql", s)
    if "." in s:
        return CallSignal(s, "dotted", s)
    return CallSignal(s, "identifier", s)


def _segments(name: str) -> list[str]:
    return [p for p in re.split(r"_+", name.lower()) if p]


def name_contains_word(name: str, word: str) -> bool:
    """`issue_token` contains `token`; `load_config_file` contains `load_config`; `tokenize` does not."""
    hay, needle = _segments(name), _segments(word)
    return bool(needle) and any(hay[i:i + len(needle)] == needle for i in range(len(hay) - len(needle) + 1))


@dataclass(frozen=True)
class Hit:
    template_id: str
    signal: str
    file: str
    line: int
    symbol: str
    detail: str
    is_import: bool = False


@dataclass(frozen=True)
class ImportEntry:
    line: int
    base: str  # `import a.b` -> "a.b"; `from a.b import c` -> "a.b" (relative imports resolved)
    names: tuple[str, ...] = ()  # names after `from ... import`; empty for plain imports

    @property
    def candidates(self) -> set[str]:
        return {self.base} | {f"{self.base}.{n}" for n in self.names}


@dataclass
class ModuleInfo:
    name: str
    file: str
    is_package: bool
    tree: ast.Module
    aliases: dict[str, str] = field(default_factory=dict)
    imported: list[ImportEntry] = field(default_factory=list)


@dataclass
class ScanResult:
    modules: dict[str, ModuleInfo]
    graph: dict[str, set[str]]  # module -> internal modules it imports
    hits: list[Hit]
    affordances: list[Affordance]
    style: StyleSample
    skipped_files: list[str]

    @property
    def imported_modules(self) -> list[str]:
        """Top-level names of every absolute import in the scanned source (internal ones included)."""
        return sorted({e.base.split(".")[0] for info in self.modules.values() for e in info.imported if e.base})

    def connectivity(self, module: str) -> int:
        importers = {m for m, targets in self.graph.items() if module in targets}
        return len((importers | self.graph.get(module, set())) - {module})


def _module_name(rel_to_source: Path) -> tuple[str, bool]:
    parts = list(rel_to_source.with_suffix("").parts)
    if parts[-1] == "__init__":
        return ".".join(parts[:-1]), True
    return ".".join(parts), False


def _resolve_imports(info: ModuleInfo) -> None:
    parts = info.name.split(".")
    package = parts if info.is_package else parts[:-1]
    for node in ast.walk(info.tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                info.imported.append(ImportEntry(node.lineno, alias.name))
                if alias.asname:
                    info.aliases[alias.asname] = alias.name
                else:
                    head = alias.name.split(".")[0]
                    info.aliases[head] = head
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package[:len(package) - (node.level - 1)] if node.level > 1 else package
                module = ".".join(base + (node.module.split(".") if node.module else []))
            else:
                module = node.module or ""
            info.imported.append(ImportEntry(node.lineno, module, tuple(a.name for a in node.names if a.name != "*")))
            for alias in node.names:
                if alias.name != "*":
                    info.aliases[alias.asname or alias.name] = f"{module}.{alias.name}"


def _resolve_name(expr: ast.AST, aliases: dict[str, str]) -> str:
    if isinstance(expr, ast.Name):
        return aliases.get(expr.id, expr.id)
    if isinstance(expr, ast.Attribute):
        return f"{_resolve_name(expr.value, aliases)}.{expr.attr}"
    if isinstance(expr, ast.Call):
        return f"{_resolve_name(expr.func, aliases)}()"
    return "?"


def _docstring_nodes(tree: ast.Module) -> set[int]:
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) \
                    and isinstance(first.value.value, str):
                ids.add(id(first.value))
    return ids


def _walk_with_symbol(node: ast.AST, qual: str):
    """Yield (node, enclosing qualname). Decorators belong to the function they decorate."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            inner = child.name if qual == MODULE else f"{qual}.{child.name}"
            yield child, inner
            yield from _walk_with_symbol(child, inner)
        else:
            yield child, qual
            yield from _walk_with_symbol(child, qual)


class _Matcher:
    def __init__(self, catalogue: Catalogue):
        self.imports = [(t.id, s) for t in catalogue.templates for s in t.signals.imports]
        self.calls = [(t.id, compile_call_signal(s)) for t in catalogue.templates for s in t.signals.calls]

    def scan(self, info: ModuleInfo) -> list[Hit]:
        hits: list[Hit] = []
        docstrings = _docstring_nodes(info.tree)

        def add(tid, sig, node, symbol, detail, is_import=False):
            hits.append(Hit(tid, sig, info.file, getattr(node, "lineno", 0), symbol, detail, is_import))

        for node, symbol in _walk_with_symbol(info.tree, MODULE):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for entry in info.imported:
                    if entry.line != node.lineno:
                        continue
                    for tid, sig in self.imports:
                        if any(c == sig or c.startswith(sig + ".") for c in entry.candidates):
                            add(tid, sig, node, symbol, f"import {entry.base}", is_import=True)
            elif isinstance(node, ast.Call):
                self._match_call(node, symbol, info, add)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self._match_def(node, symbol, add)
            elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
                self._match_text(node, node.value, symbol, add)
            elif isinstance(node, (ast.List, ast.Tuple)) and node.elts and all(
                    isinstance(e, ast.Constant) and isinstance(e.value, str) for e in node.elts):
                self._match_text(node, " ".join(e.value for e in node.elts), symbol, add, phrases_only=True)
        return hits

    def _match_call(self, node: ast.Call, symbol: str, info: ModuleInfo, add) -> None:
        resolved = _resolve_name(node.func, info.aliases)
        raw = ast.unparse(node.func)
        last = resolved.rsplit(".", 1)[-1]
        for tid, sig in self.calls:
            if sig.form == "dotted":
                ok = resolved == sig.key or raw == sig.key or raw.endswith("." + sig.key)
            elif sig.form == "callname":
                ok = resolved.endswith(sig.key) if "." in sig.key else last == sig.key
            elif sig.form == "method":
                ok = isinstance(node.func, ast.Attribute) and node.func.attr == sig.key
            elif sig.form == "identifier":
                ok = name_contains_word(last, sig.key)
            elif sig.form == "keyword":
                ok = any(kw.arg == sig.key and isinstance(kw.value, ast.Constant) and str(kw.value.value) == sig.value
                         for kw in node.keywords)
            else:
                continue
            if ok:
                suffix = f", {sig.key}={sig.value}" if sig.form == "keyword" else ""
                add(tid, sig.raw, node, symbol, f"call {resolved}(){suffix}".replace("()()", "()"))

    def _match_def(self, node: ast.FunctionDef | ast.AsyncFunctionDef, symbol: str, add) -> None:
        for tid, sig in self.calls:
            if sig.form == "decorator":
                for dec in node.decorator_list:
                    target = dec.func if isinstance(dec, ast.Call) else dec
                    if isinstance(target, ast.Attribute) and target.attr == sig.key:
                        route = ""
                        if isinstance(dec, ast.Call) and dec.args and isinstance(dec.args[0], ast.Constant):
                            route = f"({dec.args[0].value!r})"
                        add(tid, sig.raw, dec, symbol, f"@{ast.unparse(target)}{route}")
            elif sig.form == "identifier" and name_contains_word(node.name, sig.key):
                add(tid, sig.raw, node, symbol, f"def {node.name}")

    def _match_text(self, node: ast.AST, text: str, symbol: str, add, phrases_only: bool = False) -> None:
        for tid, sig in self.calls:
            if sig.form == "phrase" and sig.key in text:
                add(tid, sig.raw, node, symbol, f"literal {sig.key!r}")
            elif sig.form == "sql" and not phrases_only and re.search(
                    rf"(?:^|;)\s*{re.escape(sig.key)}\b", text, flags=re.MULTILINE):
                add(tid, sig.raw, node, symbol, f"SQL {sig.key}")  # statement keyword, not `ON DELETE CASCADE`


def _source_files(root: Path, source_root: Path, packages: list[str]) -> list[tuple[Path, str, bool]]:
    files = []
    for path in sorted(root.rglob("*.py")):
        rel = path.relative_to(root)
        if is_excluded(rel) or is_test_path(rel):
            continue
        try:
            rel_src = path.relative_to(source_root)
        except ValueError:
            continue
        if packages and rel_src.parts[0] not in packages and rel_src.with_suffix("").parts[0] not in packages:
            continue
        name, is_package = _module_name(rel_src)
        files.append((path, name, is_package))
    return files


def _aggregate(hits: list[Hit], catalogue: Catalogue, result: ScanResult) -> list[Affordance]:
    groups: dict[tuple[str, str, str], list[Hit]] = defaultdict(list)
    for hit in hits:
        groups[(hit.template_id, hit.file, hit.symbol)].append(hit)
    module_of = {info.file: name for name, info in result.modules.items()}
    imports_in_file = {(h.template_id, h.file) for h in hits if h.is_import}
    affordances = []
    for (tid, file, symbol), group in groups.items():
        if symbol == MODULE and all(h.is_import for h in group) and any(
                k[0] == tid and k[1] == file and k[2] != MODULE for k in groups):
            continue  # the import is already evidenced by symbol-level hits in the same file
        details = sorted({h.detail for h in group}, key=lambda d: (not d.startswith("import"), d))
        evidence = "; ".join(details[:4]) + (f"; +{len(details) - 4} more" if len(details) > 4 else "")
        if all(h.is_import for h in group):
            strength = 1
        else:
            strength = 3 if (tid, file) in imports_in_file else 2
        affordances.append(Affordance(
            kind=catalogue.template(tid).affordance, template_id=tid, file=file, symbol=symbol,
            evidence=evidence, touchpoints=result.connectivity(module_of.get(file, "")), strength=strength,
        ))
    # Rank: strength, then files where the template matches most often (10 routes beat 1), then touchpoints.
    density = defaultdict(int)
    for a in affordances:
        density[(a.template_id, a.file)] += 1
    return sorted(affordances, key=lambda a: (a.template_id, -a.strength, -density[(a.template_id, a.file)],
                                              -a.touchpoints, a.file, a.symbol))


def _style(root: Path, result: ScanResult) -> StyleSample:
    ranked = sorted(result.modules.values(), key=lambda m: (-result.connectivity(m.name), m.file))
    code: list[str] = []
    for info in ranked:
        source = (root / info.file).read_text(errors="replace")
        for node in info.tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and 4 <= node.end_lineno - node.lineno <= 25:
                code.append(f"# {info.file}\n{ast.get_source_segment(source, node)}")
                break
        if len(code) == 3:
            break
    tests: list[str] = []
    for path in sorted(root.rglob("test_*.py")):
        rel = path.relative_to(root)
        if is_excluded(rel):
            continue
        source = path.read_text(errors="replace")
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_") \
                    and 2 <= node.end_lineno - node.lineno <= 20:
                tests.append(f"# {rel.as_posix()}\n{ast.get_source_segment(source, node)}")
                break
        if len(tests) == 2:
            break
    return StyleSample(code=code, tests=tests)


def scan_repository(root: Path, source_root: Path, packages: list[str], catalogue: Catalogue) -> ScanResult:
    modules: dict[str, ModuleInfo] = {}
    skipped: list[str] = []
    for path, name, is_package in _source_files(root, source_root, packages):
        rel = path.relative_to(root).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"), filename=rel)
        except SyntaxError:
            skipped.append(rel)
            continue
        info = ModuleInfo(name=name, file=rel, is_package=is_package, tree=tree)
        _resolve_imports(info)
        modules[name] = info

    def longest_internal(dotted: str) -> str:
        while dotted and dotted not in modules:
            dotted = dotted.rpartition(".")[0]
        return dotted

    graph: dict[str, set[str]] = {}
    for name, info in modules.items():
        targets = set()
        for entry in info.imported:
            # `from pkg import sub` connects to pkg.sub when it is a module, otherwise to pkg itself
            wanted = [f"{entry.base}.{n}" if f"{entry.base}.{n}" in modules else entry.base for n in entry.names] \
                or [entry.base]
            targets |= {t for t in map(longest_internal, wanted) if t and t != name}
        graph[name] = targets

    matcher = _Matcher(catalogue)
    hits = [hit for info in modules.values() for hit in matcher.scan(info)]
    result = ScanResult(modules=modules, graph=graph, hits=hits, affordances=[], style=StyleSample(),
                        skipped_files=skipped)
    result.affordances = _aggregate(hits, catalogue, result)
    result.style = _style(root, result)
    return result
