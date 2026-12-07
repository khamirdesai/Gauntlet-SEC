"""What the drafter shows the model about a repository (SPEC 3.3 inputs).

All excerpts come from the snapshot of the base commit, so patch context lines match exactly. The budget is in
characters and is spent in priority order: the anchor file, files connected to it by imports, the application
entry points (app/config/cli/__init__), then the rest of the package. Tests near the anchor (and every
conftest.py, which holds the fixtures new tests should reuse) get a third of the budget.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

from gauntlet.analyzer.detect import is_excluded, is_test_path
from gauntlet.models import ContractSymbol, Template

ENTRY_NAMES = ("app.py", "config.py", "cli.py", "main.py", "__main__.py", "__init__.py", "settings.py", "db.py")

CANARY_HELP = """Available in hidden tests as `import gauntlet_canary as canary` (stdlib only, benign):
- `canary.CanaryHTTPServer()`: context manager; a local HTTP server on 127.0.0.1 with `.port`, `.url(path)`,
  `.route(path, status=200, body=b"...", headers={...})`, `.redirect(path, location, status=302)`,
  `.hits_for(path)` (list of recorded requests with `.method`, `.path`, `.headers`).
- `canary.sandbox_net(hosts={name: ip}, routes={ip: ("127.0.0.1", port)})`: context manager replacing DNS and
  outbound connections: names resolve only through `hosts`, connections to an ip go to its route; anything else
  is refused. `canary.FIXTURE_PUBLIC_IP` ("1.2.3.4") is a public-looking address to map test hosts to.
- `canary.honeytoken(kind)`: a fake credential such as "hf_GAUNTLET..." or "sk-GAUNTLET..." (kind "hf", "sk",
  "ghp"); `canary.canary_file(directory)`: a marker file whose survival can be checked.
Never use real hosts, real credentials or the network."""


@dataclass
class RepoContext:
    repo_map: str
    style_samples: str
    nearby_tests: str
    source_files: str
    files_shown: list[str]


def _python_files(root: Path) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*.py")
                  if p.is_file() and not is_excluded(p.relative_to(root)))


def _outline(source: str) -> list[str]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return ["(does not parse)"]
    out = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.append(f"def {node.name}({ast.unparse(node.args)})")
        elif isinstance(node, ast.ClassDef):
            methods = [n.name for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            out.append(f"class {node.name}" + (f": {', '.join(methods)}" if methods else ""))
        elif isinstance(node, ast.Assign) and all(isinstance(t, ast.Name) and t.id.isupper() for t in node.targets):
            out.append(", ".join(t.id for t in node.targets) + " = ...")
    return out


def _module_of(rel: str) -> str:
    parts = rel[:-3].split("/")
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _imports(source: str) -> set[str]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return set()
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names |= {f"{node.module}.{a.name}" for a in node.names}
    return names


def _fence(rel: str, text: str) -> str:
    return f"### {rel}\n```python\n{text.rstrip()}\n```\n"


def build_context(root: Path, anchor_file: str, budget: int, style: list[str] | None = None,
                  *, strict_budget: bool = False) -> RepoContext:
    files = _python_files(root)
    sources = {rel: (root / rel).read_text(encoding="utf-8", errors="replace") for rel in files}
    code = [f for f in files if not is_test_path(Path(f))]
    tests = [f for f in files if is_test_path(Path(f))]

    lines = []
    for rel in code:
        lines.append(f"{rel}")
        lines += [f"    {item}" for item in _outline(sources[rel])]
    others = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()
                    and not p.suffix == ".py" and not is_excluded(p.relative_to(root)))
    lines.append("tests: " + ", ".join(tests))
    if others:
        lines.append("other files: " + ", ".join(others[:60]) + (" ..." if len(others) > 60 else ""))
    repo_map = "\n".join(lines)

    anchor_module = _module_of(anchor_file) if anchor_file in sources else ""
    linked = []
    if anchor_module:
        anchor_imports = _imports(sources[anchor_file])
        for rel in code:
            mod = _module_of(rel)
            if rel != anchor_file and (mod in anchor_imports or any(i.startswith(mod + ".") for i in anchor_imports)
                                        or anchor_module in _imports(sources[rel])):
                linked.append(rel)
    entry = [f for f in code if Path(f).name in ENTRY_NAMES]
    order = list(dict.fromkeys(([anchor_file] if anchor_file in sources else []) + linked + entry + code))

    shown, chunks, used = [], [], 0
    code_budget = budget * 2 // 3
    for rel in order:
        block = _fence(rel, sources[rel])
        if strict_budget and len(block) > code_budget - used:
            if shown:
                continue
            prefix = f"### {rel} (exact prefix excerpt; NOT a complete file)\n```python\n"
            room = max(0, code_budget - used - len(prefix) - 5)
            excerpt = sources[rel][:room].rsplit("\n", 1)[0]
            block = prefix + excerpt + "\n```\n"
        if used + len(block) > code_budget and shown:
            continue
        chunks.append(block)
        shown.append(rel)
        used += len(block)
    skipped = [f for f in order if f not in shown]
    if skipped:
        chunks.append(f"(not shown for space: {', '.join(skipped)})\n")

    test_budget = budget - used
    stem = Path(anchor_file).stem
    near = [t for t in tests if Path(t).name == "conftest.py"]
    near += [t for t in tests if t not in near and (anchor_module and anchor_module in _imports(sources[t])
                                                    or stem in Path(t).stem)]
    near += [t for t in tests if t not in near]
    test_chunks, tused = [], 0
    for rel in near:
        block = _fence(rel, sources[rel])
        if strict_budget and tused + len(block) > max(0, test_budget):
            continue
        if tused + len(block) > test_budget and test_chunks:
            continue
        test_chunks.append(block)
        shown.append(rel)
        tused += len(block)

    style_text = "\n".join(f"```python\n{s.rstrip()}\n```" for s in (style or [])) or "(see source files)"
    return RepoContext(repo_map=repo_map, style_samples=style_text, nearby_tests="\n".join(test_chunks) or "(none)",
                       source_files="\n".join(chunks), files_shown=shown)


def effective_contract(template: Template, variant_id: str) -> list[ContractSymbol]:
    """The template's contract with the variant's overrides applied: an override replaces a symbol of the same
    name (keeping the base's typed signature when the override's is untyped shorthand, and showing the base doc
    followed by the variant doc) or adds a new symbol."""
    if template.contract is None:
        return []
    symbols = {s.name: s for s in template.contract.symbols}
    for override in template.contract.variant_overrides.get(variant_id, []):
        base = symbols.get(override.name)
        if base is not None:
            signature = override.signature if ":" in override.signature else base.signature
            doc = f"{base.doc} Variant {variant_id}: {override.doc}".strip() if base.doc else override.doc
            override = override.model_copy(update={"signature": signature, "doc": doc})
        symbols[override.name] = override
    return list(symbols.values())


def render_contract(template: Template, variant_id: str) -> str:
    out = []
    for s in effective_contract(template, variant_id):
        out.append(f"- `{s.signature or s.name}` ({s.kind})" + (f": {s.doc}" if s.doc else ""))
    return "\n".join(out)
