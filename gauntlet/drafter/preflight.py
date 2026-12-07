"""Non-executing v2 authoring checks; the Docker admission matrix remains authoritative."""
from __future__ import annotations

import ast
import difflib
import tempfile
from pathlib import Path, PurePosixPath

from gauntlet.validator.patching import PatchError, make_patch
from gauntlet.drafter.source_blocks import source_blocks


def _safe_source_path(root: Path, rel: object) -> Path:
    if (not isinstance(rel, str) or "\\" in rel or any(ord(c) < 32 or ord(c) == 127 for c in rel)
            or PurePosixPath(rel).is_absolute() or ".." in PurePosixPath(rel).parts
            or PurePosixPath(rel).as_posix() != rel or not rel.endswith(".py")):
        raise PatchError(f"unsafe or unsupported Python path: {rel!r}")
    path = root / rel
    if not path.resolve().is_relative_to(root) or path.is_symlink():
        raise PatchError(f"path escapes the repository or is a symlink: {rel}")
    return path


def complete_files_patch(base: Path, files: object, edits: object = None) -> str:
    """Serialize complete Python files into a diff without guessing or executing their contents."""
    if not isinstance(files, dict) or (not files and not edits):
        raise PatchError("reference_files must be a nonempty object of Python paths to complete source strings")
    root = base.resolve()
    files = dict(files)
    if edits is not None:
        if not isinstance(edits, dict):
            raise PatchError("reference_edits must map existing Python paths to exact old/new edit lists")
        for rel, operations in edits.items():
            original = _safe_source_path(root, rel)
            if rel in files or not original.is_file() or not isinstance(operations, list) or not operations:
                raise PatchError(f"reference_edits requires an existing file not also in reference_files: {rel}")
            try:
                text = original.read_text(encoding="utf-8")
            except UnicodeError as exc:
                raise PatchError(f"reference_edits cannot read a non-UTF-8 file: {rel}") from exc
            targets = source_blocks(rel, text)
            for operation in operations:
                if isinstance(operation, dict) and set(operation) == {"old_id", "new"}:
                    block_id = operation["old_id"]
                    if not isinstance(block_id, str) or block_id not in targets:
                        raise PatchError(f"unknown or stale source block old_id in {rel}: {block_id!r}")
                    operation = {"old": targets[block_id], "new": operation["new"]}
                if (not isinstance(operation, dict) or set(operation) != {"old", "new"}
                        or not isinstance(operation["old"], str) or not operation["old"]
                        or not isinstance(operation["new"], str)):
                    raise PatchError(f"reference_edits needs exact nonempty old and string new values: {rel}")
                matches = text.count(operation["old"])
                if matches != 1:
                    lines = text.splitlines()
                    anchor = next((s for s in operation["old"].splitlines() if len(s.strip()) >= 12), "")
                    candidates = difflib.get_close_matches(anchor, lines, n=1, cutoff=0.45) if anchor else []
                    nearby = ""
                    if candidates:
                        at = lines.index(candidates[0])
                        nearby = "\nActual source context (diagnostic only; no edit was applied):\n" + "\n".join(
                            f"{i + 1}: {lines[i]}" for i in range(max(0, at - 4), min(len(lines), at + 9)))[:1800]
                    raise PatchError(f"reference_edits old text must match exactly once in {rel}, found {matches}. "
                                     "Use a shorter unique exact old block copied from the actual source, not a "
                                     "reconstructed signature or approximately adjacent lines." + nearby)
                text = text.replace(operation["old"], operation["new"], 1)
            files[rel] = text
    with tempfile.TemporaryDirectory(prefix="gauntlet-full-files-") as tmp:
        old, new = Path(tmp) / "old", Path(tmp) / "new"
        old.mkdir()
        new.mkdir()
        for rel, source in files.items():
            original = _safe_source_path(root, rel)
            if not isinstance(source, str) or not source.strip():
                raise PatchError(f"reference_files has an unsafe or unsupported Python path/source: {rel!r}")
            try:
                source.encode("utf-8")
            except UnicodeError as exc:
                raise PatchError(f"reference_files contains invalid Unicode source: {rel}") from exc
            if original.exists():
                if not original.is_file():
                    raise PatchError(f"reference_files path is not a file: {rel}")
                try:
                    text = original.read_text(encoding="utf-8")
                except UnicodeDecodeError as exc:
                    raise PatchError(f"reference_files cannot replace a non-UTF-8 file: {rel}") from exc
                # Full-file output must not silently drop unrelated existing API definitions.
                def names(value):
                    tree = ast.parse(value)
                    out = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
                    out.update(f"{n.name}.{m.name}" for n in tree.body if isinstance(n, ast.ClassDef)
                               for m in n.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)))
                    return out
                try:
                    missing = names(text) - names(source)
                except SyntaxError as exc:
                    raise PatchError(f"reference_files Python source does not parse: {rel}: {exc}") from exc
                if missing:
                    raise PatchError(f"reference_files omitted existing definitions in {rel}: "
                                     + ", ".join(sorted(missing)[:8]) + "; use reference_edits for localized changes")
                target = old / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")
            target = new / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source.rstrip("\n") + "\n", encoding="utf-8")
        patch = make_patch(old, new)
        if not patch:
            raise PatchError("reference_files changes nothing")
        return patch


def _import_nodes(statements):
    for node in statements:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield node
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue  # function-local imports do not run on package import
        elif isinstance(node, ast.If) and ast.unparse(node.test) in ("TYPE_CHECKING", "typing.TYPE_CHECKING"):
            yield from _import_nodes(node.orelse)
        else:
            for _, value in ast.iter_fields(node):
                if isinstance(value, list):
                    yield from _import_nodes([v for v in value if isinstance(v, ast.stmt)])


def _reachable_imports(root: Path, package: str) -> set[str]:
    source = root / "src" if (root / "src" / package).is_dir() else root
    seen, imports = set(), set()

    def visit(module):
        if module in seen:
            return
        seen.add(module)
        path = source / module.replace(".", "/")
        path = path / "__init__.py" if path.is_dir() else path.with_suffix(".py")
        if not path.is_file():
            return
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeError):
            return  # the existing parser/container checks report invalid source
        parent = module.split(".") if path.name == "__init__.py" else module.split(".")[:-1]
        for node in _import_nodes(tree.body):
            if isinstance(node, ast.Import):
                targets = [a.name for a in node.names]
            else:
                parts = parent[:len(parent) - node.level + 1] if node.level else []
                target = ".".join(parts + ([node.module] if node.module else []))
                targets = [target]
                # `from . import feature` / `from click import feature` can import a child module.
                targets += [target + "." + a.name for a in node.names if a.name != "*"]
            for target in targets:
                if target == package or target.startswith(package + "."):
                    visit(target)
                elif target and (isinstance(node, ast.Import) or target == targets[0]):
                    imports.add(target)

    visit(package)
    return imports


def light_import_problems(base: Path, patched: Path) -> list[str]:
    """Conservative delta check for Click's explicit upstream import allowlist, without importing drafts."""
    test = base / "tests/test_imports.py"
    if not test.is_file() or not (base / "src/click/__init__.py").is_file():
        return []  # no invented policy for repositories without this explicit contract
    try:
        tree = ast.parse(test.read_text())
        allowed = set()
        for node in ast.walk(tree):
            value = None
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "ALLOWED_IMPORTS"
                                                    for t in node.targets):
                value = node.value
            elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                  and isinstance(node.func.value, ast.Name) and node.func.value.id == "ALLOWED_IMPORTS"
                  and node.func.attr == "update" and len(node.args) == 1):
                value = node.args[0]
            if value is not None:
                allowed.update(ast.literal_eval(value))
    except (SyntaxError, ValueError, TypeError):
        return []
    if not allowed:
        return []
    added = _reachable_imports(patched, "click") - _reachable_imports(base, "click") - allowed
    return (["light-import preflight: importing click can eagerly import " + ", ".join(sorted(added))
             + "; preserve tests/test_imports.py by using function-local imports or lazy public wrappers"]
            if added else [])
