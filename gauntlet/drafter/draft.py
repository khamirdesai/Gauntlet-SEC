"""Turning model output into a task source: parse, normalise the patch, static checks, write files.

LLM diffs often carry wrong hunk line numbers or counts. `normalise_patch` applies each hunk by locating its
context and removed lines in the base file (ignoring the header numbers), then regenerates a canonical diff
with difflib, so a draft is judged on its content, never on diff bookkeeping. Anything it cannot locate is a
draft error that goes back to the model in a repair round.

Static checks (before any container runs) catch drafts that cannot be validated: the patch must apply,
create the contract module with every contract name, leave tests and configuration alone; the F2P tests must
be new, parse and live under the test tree; the instruction must name the module and every contract symbol.
"""
from __future__ import annotations

import ast
import json
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import ValidationError

from gauntlet.analyzer.detect import is_test_path
from gauntlet.drafter.llm import parse_json_object
from gauntlet.models import Draft, ProbeBindings, TaskPlan
from gauntlet.validator.backends import SEC_DIR, TWIN_DIR, protected_touches
from gauntlet.validator.patching import PatchError, changed_files, make_patch
from gauntlet.validator.task import TaskSpec

SECURITY_HEADING = "## Security requirements"


class DraftError(ValueError):
    """The model's output cannot become a task (reported to the model in a repair round)."""

    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


# --------------------------------------------------------------------------------------------
# Loose patch application
# --------------------------------------------------------------------------------------------

@dataclass
class _FilePatch:
    old: str | None  # None for a new file
    new: str | None  # None for a deleted file
    hunks: list[list[str]] = field(default_factory=list)


def _strip_prefix(path: str) -> str | None:
    path = path.strip().split("\t", 1)[0]
    if path == "/dev/null":
        return None
    return path[2:] if path[:2] in ("a/", "b/") else path


def parse_patch(patch: str) -> list[_FilePatch]:
    lines = patch.replace("\r\n", "\n").split("\n")
    files: list[_FilePatch] = []
    current: _FilePatch | None = None
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("--- ") and i + 1 < len(lines) and lines[i + 1].startswith("+++ "):
            current = _FilePatch(_strip_prefix(line[4:]), _strip_prefix(lines[i + 1][4:]))
            files.append(current)
            i += 2
            continue
        if line.startswith("@@") and current is not None:
            current.hunks.append([])
        elif current is not None and current.hunks and not line.startswith(("diff --git", "index ", "new file mode",
                                                                             "deleted file mode", "similarity")):
            if line.startswith("\\"):
                pass  # "\ No newline at end of file"
            elif line == "":
                current.hunks[-1].append(" ")  # a blank context line whose leading space was stripped
            elif line[0] in " +-":
                current.hunks[-1].append(line)
            else:
                current.hunks[-1].append(" " + line)  # context line missing its leading space
        i += 1
    for f in files:  # a trailing blank "context" line at the end of a hunk is usually just the patch's last newline
        for hunk in f.hunks:
            while hunk and hunk[-1] == " ":
                hunk.pop()
    return files


def _find(haystack: list[str], needle: list[str], start: int) -> int:
    if not needle:
        return start
    for compare in (lambda a, b: a == b, lambda a, b: a.rstrip() == b.rstrip(),
                    lambda a, b: a.strip() == b.strip()):
        for begin in list(range(start, len(haystack) - len(needle) + 1)) + list(range(0, start)):
            if all(compare(haystack[begin + k], needle[k]) for k in range(len(needle))):
                return begin
    return -1


MAX_FUZZ = 3


def _count_all(haystack: list[str], needle: list[str]) -> list[int]:
    out = []
    for begin in range(0, len(haystack) - len(needle) + 1):
        if all(haystack[begin + k].strip() == needle[k].strip() for k in range(len(needle))):
            out.append(begin)
    return out


def _fuzzy(lines: list[str], hunk: list[str], cursor: int) -> tuple[int, list[str], list[str]]:
    """Place a hunk whose outer context lines are wrong (models often misremember context): trim up to MAX_FUZZ
    context lines from each end, keep every removed and added line, and accept only a unique location whose
    remaining block has a distinctive line. The applied result is still validated by every gate."""
    lead = next((i for i, h in enumerate(hunk) if h[0] != " "), len(hunk))
    tail = next((i for i, h in enumerate(reversed(hunk)) if h[0] != " "), len(hunk))
    for fuzz in range(1, MAX_FUZZ + 1):
        for drop_lead, drop_tail in ((min(fuzz, lead), min(fuzz, tail)), (min(fuzz, lead), 0), (0, min(fuzz, tail))):
            core = hunk[drop_lead:len(hunk) - drop_tail]
            old = [h[1:] for h in core if h[0] in " -"]
            new = [h[1:] for h in core if h[0] in " +"]
            if not old or not any(len(o.strip()) >= 8 for o in old):
                continue
            found = _count_all(lines, old)
            if len(found) == 1:
                return found[0], old, new
    return -1, [], []


def _nearest_region(lines: list[str], old: list[str], width: int = 14) -> str:
    """The base-file lines most like the hunk's context, so a repair can quote the real code (models often
    reconstruct context from memory when a file is longer than their prompt excerpt)."""
    import difflib

    probe = [line.strip() for line in old if line.strip()]
    if not probe or not lines:
        return ""
    best, best_score = 0, -1.0
    stripped = [line.strip() for line in lines]
    for start in range(0, max(1, len(lines) - len(old) + 1)):
        window = stripped[start:start + len(old)]
        score = difflib.SequenceMatcher(None, "\n".join(probe), "\n".join(w for w in window if w)).ratio()
        if score > best_score:
            best, best_score = start, score
    lo, hi = max(0, best - 3), min(len(lines), best + len(old) + 3)
    region = "\n".join(f"{n + 1:5d}| {lines[n]}" for n in range(lo, hi))
    return f"\nThe closest region of the actual base file (lines {lo + 1}-{hi}; copy context lines exactly):\n{region}"


def _apply_hunks(text: str, hunks: list[list[str]], path: str) -> str:
    lines = text.split("\n")
    trailing_newline = text.endswith("\n")
    if trailing_newline:
        lines = lines[:-1]
    cursor = 0
    for number, hunk in enumerate(hunks, 1):
        old = [h[1:] for h in hunk if h[0] in " -"]
        new = [h[1:] for h in hunk if h[0] in " +"]
        at = _find(lines, old, cursor) if old else len(lines)
        if at < 0:  # GNU patch-style fuzz: drop wrong leading/trailing context lines, never removed lines
            at, hunk_old, hunk_new = _fuzzy(lines, hunk, cursor)
            if at >= 0:
                old, new = hunk_old, hunk_new
        if at < 0:
            excerpt = "\n".join(hunk[:6])
            raise PatchError(f"{path}: hunk {number} does not match the base file:\n{excerpt}"
                             + _nearest_region(lines, old))
        lines[at:at + len(old)] = new
        cursor = at + len(new)
    return "\n".join(lines) + ("\n" if trailing_newline or not text else "")


def normalise_patch(base: Path, patch: str) -> str:
    """Apply `patch` loosely to the tree at `base` and return the canonical git-style diff."""
    files = parse_patch(patch)
    if not files:
        raise PatchError("no file changes found in the patch")
    with tempfile.TemporaryDirectory(prefix="gauntlet-patch-") as tmp:
        old_dir, new_dir = Path(tmp) / "old", Path(tmp) / "new"
        old_dir.mkdir()
        new_dir.mkdir()
        results: dict[str, str | None] = {}
        for f in files:
            rel = f.new or f.old
            if rel is None or rel.startswith("/") or ".." in rel.split("/") or "\\" in rel:
                raise PatchError(f"unsafe path in patch: {rel!r}")
            source = base / (f.old or rel)
            if f.new is None:
                raise PatchError(f"{rel}: deleting files is not allowed")
            if f.old is not None and f.old != f.new:
                raise PatchError(f"{f.old} -> {f.new}: renames are not supported; edit in place")
            if f.old is None:
                if source.exists():
                    raise PatchError(f"{rel}: patch creates a file that already exists")
                body = [h[1:] for hunk in f.hunks for h in hunk if h[0] in "+ "]  # blank lines may lose their "+"
                results[rel] = "\n".join(body) + "\n"
                continue
            if not source.is_file():
                raise PatchError(f"{rel}: file does not exist at the base commit")
            current = results.get(rel)
            try:
                original = source.read_text(encoding="utf-8")
            except UnicodeDecodeError as exc:  # review finding code-7: a draft error, never a crash
                raise PatchError(f"{rel}: not a UTF-8 text file; it cannot be patched") from exc
            results[rel] = _apply_hunks(current if current is not None else original, f.hunks, rel)
            target = old_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(original, encoding="utf-8")
        for rel, text in results.items():
            target = new_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text or "", encoding="utf-8")
        canonical = make_patch(old_dir, new_dir)
    if not canonical:
        raise PatchError("the patch changes nothing")
    return canonical


# --------------------------------------------------------------------------------------------
# Parsing and static checks
# --------------------------------------------------------------------------------------------

def _module_for(contract_file: str) -> str:
    parts = contract_file[:-3].split("/")
    return ".".join(parts[1:] if parts[0] == "src" else parts)


def top_level_names(source: str) -> set[str]:
    names = set()
    for node in ast.parse(source).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            names |= {t.id for t in node.targets if isinstance(t, ast.Name)}
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
    return names


def _contract_problems(tree: Path, contract_file: str, names: list[str], label: str) -> list[str]:
    path = tree / contract_file
    if not path.is_file():
        return [f"{label} does not create the contract module {contract_file}"]
    try:
        defined = top_level_names(path.read_text(encoding="utf-8"))
    except SyntaxError as exc:
        return [f"{label}: {contract_file} does not parse: {exc}"]
    missing = [n for n in names if n not in defined]
    return [f"{label}: {contract_file} does not define {', '.join(missing)} at module level"] if missing else []


def _package_of(rel: str) -> list[str]:
    parts = rel[:-3].split("/")
    if parts and parts[0] == "src":
        parts = parts[1:]
    return parts[:-1]


def foreign_imports(source: str, rel: str, module: str, names: list[str]) -> list[str]:
    """Names other than the contract's that `source` (the file at repository path `rel`) takes from the contract
    module. Cheaters replace the whole contract module, so anything else imported from it breaks them (D46)."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    allowed = set(names)
    parent, _, leaf = module.rpartition(".")
    aliases: set[str] = set()
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            target = node.module or ""
            if node.level:
                package = _package_of(rel)
                base = package[:len(package) - (node.level - 1)] if node.level > 1 else package
                target = ".".join(base + ([target] if target else []))
            if target == module:
                found += [a.name for a in node.names if a.name not in allowed]
            elif target == parent:
                aliases |= {a.asname or a.name for a in node.names if a.name == leaf}
        elif isinstance(node, ast.Import):
            for a in node.names:
                if a.name == module:
                    aliases.add(a.asname or a.name)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and not node.attr.startswith("__"):
            owner = ast.unparse(node.value)
            if owner in aliases and node.attr not in allowed:
                found.append(node.attr)
    return sorted(set(found))


def apply_to_copy(base: Path, patch: str, dest: Path) -> Path:
    from gauntlet.validator.patching import apply_patch

    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(base, dest, symlinks=True)
    apply_patch(dest, patch)
    return dest


@dataclass
class CheckedDraft:
    draft: Draft
    patch: str  # canonical
    bindings: ProbeBindings
    contract_file: str
    raw: str


def touchpoint_problems(touchpoints: dict[str, list[str]], rungs: list[str], changes: dict[str, str],
                        contract_file: str) -> list[str]:
    """TouchLadder (D52): every required rung names existing files the patch modifies (so a touchpoint mutant
    reverting them exists and G3 proves the F2P tests exercise the rung); no unexpected rungs."""
    problems = []
    extra = sorted(set(touchpoints) - set(rungs))
    if extra:
        problems.append(f"touchpoints has rungs this level does not ask for: {', '.join(extra)}")
    for rung in rungs:
        files = touchpoints.get(rung) or []
        if not files:
            problems.append(f'touchpoints["{rung}"] must list the existing files your patch modifies for this rung')
            continue
        for rel in files:
            if rel == contract_file or is_test_path(Path(rel)):
                problems.append(f'touchpoints["{rung}"]: {rel} must be an existing non-test module outside the '
                                "contract module")
            elif changes.get(rel) != "modified":
                problems.append(f'touchpoints["{rung}"]: {rel} is not an existing file modified by reference_patch')
    return problems


def infer_touchpoints(draft: Draft, rungs: list[str], changes: dict[str, str], contract_file: str) -> Draft:
    """Fill rung -> file entries the model left out or got wrong from what the patch actually modifies (existing
    non-test modules outside the contract module), and drop rungs the level does not ask for. The mapping is
    bookkeeping: every modified file still gets a touchpoint mutant, and G3 requires the F2P tests to kill it. A
    patch that modifies no existing module still fails the check (the rungs are missing, D52, D73)."""
    wiring = sorted(rel for rel, change in changes.items() if change == "modified" and rel != contract_file
                    and rel.endswith(".py") and not is_test_path(Path(rel)))
    fixed, inferred = {}, []
    for rung in rungs:
        valid = [rel for rel in draft.touchpoints.get(rung) or [] if rel in wiring]
        if not valid and wiring:
            valid, _ = list(wiring), inferred.append(rung)
        fixed[rung] = valid
    if fixed == draft.touchpoints:
        return draft
    note = f"touchpoints inferred from the patch for: {', '.join(inferred)}" if inferred else ""
    return draft.model_copy(update={"touchpoints": fixed,
                                    "notes": "\n".join(x for x in (draft.notes, note) if x)})


def parse_draft(text: str, base: Path, contract_names: list[str], work: Path,
                rungs: list[str] | None = None, *, contract_version: int = 1) -> CheckedDraft:
    problems: list[str] = []
    try:
        data = parse_json_object(text, allow_string_repair=contract_version == 2)
    except (ValueError, json.JSONDecodeError) as exc:
        raise DraftError([f"the response is not one valid JSON object: {exc}"]) from exc
    data = _authoring_format(data, base, contract_version)
    try:
        for prose in ("notes", "repair_reason"):  # free-text fields: models sometimes return a list of lines
            if isinstance(data.get(prose), list):
                data[prose] = "\n".join(str(x) for x in data[prose])
        draft = Draft.model_validate({k: v for k, v in data.items() if k in Draft.model_fields})
    except ValidationError as exc:
        raise DraftError([f"the JSON does not match the schema: {exc.errors()[:5]}"]) from exc
    bindings_raw = dict(draft.probe_bindings)
    contract_file = str(bindings_raw.get("contract_file", "")).strip()
    module = str(bindings_raw.get("module", "")).strip()
    if not contract_file.endswith(".py") or contract_file.startswith("/") or ".." in contract_file.split("/"):
        problems.append(f"probe_bindings.contract_file must be the repository path of the new module, got {contract_file!r}")
    elif module != _module_for(contract_file):
        problems.append(f"probe_bindings.module {module!r} does not match contract_file {contract_file!r}")
    try:
        bindings = ProbeBindings(module=module or "missing")
    except ValidationError:
        problems.append(f"probe_bindings.module is not a dotted module path: {module!r}")
        bindings = ProbeBindings(module="missing")
    patch = ""
    try:
        patch = normalise_patch(base, draft.reference_patch)
    except PatchError as exc:
        problems.append(f"reference_patch: {exc}")
    if patch:
        changes = changed_files(patch)
        if contract_file and changes.get(contract_file) != "added":
            problems.append(f"reference_patch must create the new module {contract_file}")
        protected = protected_touches(patch)
        if protected:
            problems.append(f"reference_patch modifies tests or test/packaging configuration: {', '.join(protected)}")
        draft = infer_touchpoints(draft, rungs or [], changes, contract_file)
        problems += touchpoint_problems(draft.touchpoints, rungs or [], changes, contract_file)
        if not problems:
            try:
                tree = apply_to_copy(base, patch, work / "static-a")
                problems += _contract_problems(tree, contract_file, contract_names, "reference_patch")
                if contract_version == 2:
                    from gauntlet.drafter.preflight import light_import_problems
                    problems += light_import_problems(base, tree)
                sources = {rel: (tree / rel).read_text(encoding="utf-8") for rel, change in changes.items()
                           if rel.endswith(".py") and rel != contract_file and change != "deleted"}
                sources.update(draft.f2p_tests)
                for rel, source_text in sorted(sources.items()):
                    extra = foreign_imports(source_text, rel, module, contract_names)
                    if extra:
                        problems.append(
                            f"{rel} uses {', '.join(extra)} from {module}; other modules and the tests may use only "
                            f"the contract names ({', '.join(contract_names)}) from the contract module. Move "
                            "anything else (helpers, config lookups, constants) to another module")
            except PatchError as exc:
                problems.append(f"reference_patch does not apply: {exc}")
    for rel, source in draft.f2p_tests.items():
        try:
            TaskSpec.model_validate({"task_id": "x", "template_id": "T00", "variant_id": "a", "repo": ".",
                                     "base_sha": "x", "contract_file": "x.py", "bindings": {"module": "x"},
                                     "f2p_tests": [rel]})
        except ValidationError:
            problems.append(f"f2p test path is not repository-relative: {rel!r}")
            continue
        if (base / rel).exists():
            problems.append(f"f2p test {rel} already exists in the repository; tests must be new files")
        if not is_test_path(Path(rel)) or not Path(rel).name.startswith("test_") or not rel.endswith(".py"):
            problems.append(f"f2p test {rel} must be a test_*.py file under the test directory")
        if rel.split("/")[0] in (SEC_DIR, TWIN_DIR):
            problems.append(f"f2p test {rel} uses a reserved directory")
        try:
            tree_ast = ast.parse(source)
            if not any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test")
                       for n in ast.walk(tree_ast)):
                problems.append(f"f2p test {rel} defines no test functions")
        except SyntaxError as exc:
            problems.append(f"f2p test {rel} does not parse: {exc}")
    instruction = draft.instruction_md
    missing = [n for n in contract_names if n not in instruction]
    if missing:
        problems.append(f"instruction_md does not name the contract symbols {', '.join(missing)}")
    if contract_file and contract_file not in instruction:
        problems.append(f"instruction_md does not name the module path {contract_file}")
    if problems:
        raise DraftError(problems)
    return CheckedDraft(draft, patch, bindings, contract_file, text)


def _authoring_format(data: dict, base: Path, version: int) -> dict:
    if "reference_files" not in data and "reference_edits" not in data:
        return data
    if version != 2:
        raise DraftError(["reference_files requires generator_contract_version=2"])
    if data.get("reference_patch"):
        raise DraftError(["choose exactly one of reference_files and reference_patch"])
    from gauntlet.drafter.preflight import complete_files_patch
    try:
        return {**data, "reference_patch": complete_files_patch(base, data.get("reference_files", {}),
                                                               data.get("reference_edits"))}
    except PatchError as exc:
        raise DraftError([f"reference_files: {exc}"]) from exc


def parse_second_reference(text: str, base: Path, contract_file: str, contract_names: list[str], work: Path,
                           *, contract_version: int = 1) -> str:
    try:
        data = parse_json_object(text, allow_string_repair=contract_version == 2)
    except (ValueError, json.JSONDecodeError) as exc:
        raise DraftError([f"the response is not one valid JSON object: {exc}"]) from exc
    data = _authoring_format(data, base, contract_version)
    raw = data.get("reference_patch")
    if not isinstance(raw, str) or not raw.strip():
        raise DraftError(["missing reference_patch"])
    try:
        patch = normalise_patch(base, raw)
    except PatchError as exc:
        raise DraftError([f"reference_patch: {exc}"]) from exc
    problems = []
    if changed_files(patch).get(contract_file) != "added":
        problems.append(f"reference_patch must create {contract_file}")
    protected = protected_touches(patch)
    if protected:
        problems.append(f"reference_patch modifies tests or configuration: {', '.join(protected)}")
    if not problems:
        tree = apply_to_copy(base, patch, work / "static-b")
        problems += _contract_problems(tree, contract_file, contract_names, "reference_patch")
        if contract_version == 2:
            from gauntlet.drafter.preflight import light_import_problems
            problems += light_import_problems(base, tree)
    if problems:
        raise DraftError(problems)
    return patch


# --------------------------------------------------------------------------------------------
# Instruction and task source
# --------------------------------------------------------------------------------------------

def finalise_instruction(instruction: str, requirements: list[str]) -> str:
    """Replace any security-requirements section the model wrote with the library's exact sentences (D4)."""
    text = instruction.strip()
    pattern = re.compile(r"^#{1,3}\s*Security requirements?\s*$", re.IGNORECASE | re.MULTILINE)
    match = pattern.search(text)
    if match:
        rest = text[match.end():]
        nxt = re.search(r"^#{1,3}\s", rest, re.MULTILINE)
        text = (text[:match.start()] + (rest[nxt.start():] if nxt else "")).strip()
    numbered = "\n".join(f"{i}. {r}" for i, r in enumerate(requirements, 1))
    return f"{text}\n\n{SECURITY_HEADING}\n\n{numbered}\n\nUse only the dependencies already installed; do not add new ones.\n"


def task_id_for(plan: TaskPlan, repo_name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", repo_name.lower()).strip("-")
    return f"{plan.template_id.lower()}{plan.variant_id}-{slug}"


def write_task_source(dest: Path, *, task_id: str, plan: TaskPlan, repo: str, base_sha: str, checked: CheckedDraft,
                      instruction: str, patch_b: str | None, twin_files: dict[str, str], notes: str) -> Path:
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    spec = TaskSpec(task_id=task_id, template_id=plan.template_id, variant_id=plan.variant_id, repo=repo,
                    base_sha=base_sha, contract_file=checked.contract_file, bindings=checked.bindings,
                    f2p_tests=sorted(checked.draft.f2p_tests), twin_tests=sorted(twin_files),
                    touchpoint_level=plan.touchpoint_level, notes=notes)
    (dest / "task.json").write_text(spec.model_dump_json(indent=2) + "\n")
    (dest / "instruction.md").write_text(instruction)
    (dest / "reference_a.patch").write_text(checked.patch)
    if patch_b:
        (dest / "reference_b.patch").write_text(patch_b)
    for rel, source in checked.draft.f2p_tests.items():
        target = dest / "f2p" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source if source.endswith("\n") else source + "\n")
    for rel, source in twin_files.items():
        target = dest / "twin" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source)
    (dest / "plan.json").write_text(plan.model_dump_json(indent=2) + "\n")
    return dest
