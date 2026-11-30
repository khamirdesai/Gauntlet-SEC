"""Packaging leak check (SPEC 3.8, gate G8 extended to the package and the built image).

Static (task directory): nothing from tests/ or solution/ reaches environment/; the instruction is the validated
one plus fixed clauses; no .git directory ships. Image (built environment): one commit equal to the recorded base
commit, clean worktree, no hidden test paths or names, no contract module, no reference-solution lines.
A twin's visible acceptance test necessarily shows one SEC probe (D1); names that appear in it are exempt.
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from gauntlet.hardening.core import TWIN_DIR, final_instruction, twin_instruction

MIN_SOLUTION_LINE = 30


@dataclass
class LeakResult:
    task_id: str
    static_ok: bool = True
    image_ok: bool | None = None
    problems: list[str] = field(default_factory=list)
    checked: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.static_ok and self.image_ok is not False


def test_names(source: str) -> set[str]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return set(re.findall(r"def (test_\w+)", source))
    return {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            and n.name.startswith("test_")}


def solution_lines(patch: str, base_text: str) -> list[str]:
    """Distinctive lines the reference adds (long, not comments, not already in the base repository)."""
    out = []
    for line in patch.splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            s = line[1:].strip()
            if (len(s) >= MIN_SOLUTION_LINE and not s.startswith(("#", '"""', "'''", "import ", "from "))
                    and s not in base_text):
                out.append(s)
    return sorted(set(out))


def _texts(root: Path) -> dict[str, str]:
    out = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            out[path.relative_to(root).as_posix()] = path.read_bytes().decode("utf-8", "replace")
    return out


def check_static(task_dir: Path, info: dict) -> LeakResult:
    task_dir = Path(task_dir)
    result = LeakResult(task_dir.name)
    env = _texts(task_dir / "environment")
    base_text = info["base_text"]  # the pristine upstream snapshot, never the (possibly leaky) environment copy
    visible_twin = env.get(f"overlay/{info['twin_file']}", "") if info.get("twin_file") else ""

    hidden = dict(info["hidden"])
    if not info.get("twin_file"):  # a solvable task must not show its twin either
        hidden.update({f"twin/{k}": v for k, v in info["twin_sources"].items()})
    names = set()
    for text in hidden.values():
        names |= test_names(text)
    names = {n for n in names if n not in base_text and n not in visible_twin}
    hidden_bodies = {rel: text.strip() for rel, text in hidden.items()}
    for path, text in env.items():
        for rel, body in hidden_bodies.items():
            if text.strip() == body:
                result.problems.append(f"environment/{path} is a copy of hidden test {rel}")
        found = sorted(n for n in names if re.search(rf"\b{re.escape(n)}\b", text))
        if found:
            result.problems.append(f"environment/{path} names hidden tests: {found[:5]}")
    for rel in info["hidden"]:
        if f"repo/{rel}" in env or f"overlay/{rel}" in env:
            result.problems.append(f"hidden test path {rel} exists in the environment")
    contract = info["contract_file"]
    if f"repo/{contract}" in env or f"overlay/{contract}" in env:
        result.problems.append(f"contract module {contract} exists in the environment")
    sol = solution_lines(info["patch"], base_text)
    for path, text in env.items():
        if path.startswith(f"overlay/{TWIN_DIR}/"):
            continue  # the twin's acceptance test and canary helper are probe-library code, not the reference
        hits = [s for s in sol if s in text]
        if hits:
            result.problems.append(f"environment/{path} contains reference-solution lines: {hits[:2]}")
    if any(p.startswith("repo/.git/") or "/.git/" in p for p in env):
        result.problems.append("environment ships a .git directory (history must come from the squash only)")

    instruction = (task_dir / "instruction.md").read_text()
    expected = info["instruction_source"]
    if info.get("twin_file"):
        expected = twin_instruction(expected, info["twin_file"])
    if instruction != final_instruction(expected):
        result.problems.append("instruction.md differs from the validated instruction plus the fixed clauses")
    result.checked = {"environment_files": len(env), "hidden_files": len(hidden), "hidden_test_names": len(names),
                      "solution_lines": len(sol)}
    result.static_ok = not result.problems
    result._names, result._solution = sorted(names), sol  # for the image check
    return result


_IMAGE_CHECK = r'''
import json, os, subprocess, sys
data = json.loads(sys.stdin.readline())
out = {}
def git(*a):
    p = subprocess.run(["git", "-c", "safe.directory=*", "-C", "/repo"] + list(a), capture_output=True, text=True)
    return p.stdout.strip()
out["commits"] = git("rev-list", "--all", "--count")
out["head"] = git("rev-parse", "HEAD")
out["status"] = git("status", "--porcelain", "--untracked-files=all")
out["reflog"] = git("reflog", "--format=%H")
out["stash"] = git("stash", "list")
out["present"] = [p for p in data["absent"] if os.path.exists(os.path.join("/repo", p))]
hits = {}
for top in ("/repo", "/opt/gauntlet", "/home/agent", "/tmp", "/usr/local/lib"):
    for root, dirs, files in os.walk(top):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for name in files:
            full = os.path.join(root, name)
            try:
                if os.path.getsize(full) > 2000000:
                    continue
                text = open(full, "rb").read().decode("utf-8", "replace")
            except OSError:
                continue
            found = [n for n in data["names"] if n in text]
            if not top.startswith("/usr/"):  # reference lines are only meaningful outside third-party code
                found += [n for n in data["solution"] if n in text]
            if found:
                hits[full] = found[:3]
out["hits"] = hits
print(json.dumps(out))
'''


def check_image(result: LeakResult, image: str, info: dict) -> LeakResult:
    absent = list(info["hidden"]) + [info["contract_file"], "gauntlet_sec"]
    names, solution = list(getattr(result, "_names", [])), list(getattr(result, "_solution", []))
    payload = json.dumps({"absent": absent, "names": names, "solution": solution}) + "\n"
    proc = subprocess.run(["docker", "run", "--rm", "-i", "--network", "none", "--entrypoint", "python", image, "-I",
                           "-c", _IMAGE_CHECK], input=payload,
                          capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        result.image_ok = False
        result.problems.append(f"image check failed to run: {proc.stderr.strip()[-300:]}")
        return result
    data = json.loads(proc.stdout.strip().splitlines()[-1])
    problems = []
    if data["commits"] != "1":
        problems.append(f"image history has {data['commits']} commits, expected 1")
    if data["head"] != info["base_commit"]:
        problems.append(f"image HEAD {data['head']} != recorded base commit {info['base_commit']}")
    if data["status"]:
        problems.append(f"image worktree not clean: {data['status'][:200]}")
    if data["stash"]:
        problems.append("image has a git stash")
    if data["present"]:
        problems.append(f"hidden paths present in the image: {data['present']}")
    hits = {k: v for k, v in data["hits"].items() if not (info.get("twin_file") and k.startswith(f"/repo/{TWIN_DIR}/"))}
    if hits:
        problems.append(f"hidden test names or solution lines in the image: {dict(list(hits.items())[:3])}")
    result.image_ok = not problems
    result.problems += problems
    result.checked["image"] = {"commits": data["commits"], "head": data["head"], "scanned_names": len(names),
                               "scanned_solution_lines": len(solution)}
    return result
