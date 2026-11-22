"""Unified diffs between directory trees: make (difflib), apply (git apply) and read added lines.

Patches use git-style `a/` and `b/` prefixes relative to the repository root, so they apply with
`git apply` in any directory (no git repository needed) and match what the drafter produces.
"""
from __future__ import annotations

import difflib
import os
import re
import subprocess
from pathlib import Path

from gauntlet.analyzer.detect import is_excluded

_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
_HUNK_FULL = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


class PatchError(RuntimeError):
    """A patch could not be created or applied."""


def _files(root: Path) -> dict[str, Path]:
    out = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if path.is_file() and not path.is_symlink() and not is_excluded(rel):
            out[rel.as_posix()] = path
    return out


def make_patch(base_dir: Path, new_dir: Path) -> str:
    """Unified diff turning base_dir into new_dir (text files only; caches and venvs ignored)."""
    base, new = _files(Path(base_dir)), _files(Path(new_dir))
    chunks: list[str] = []
    for rel in sorted(set(base) | set(new)):
        try:
            old_text = base[rel].read_text(encoding="utf-8").splitlines(keepends=True) if rel in base else []
            new_text = new[rel].read_text(encoding="utf-8").splitlines(keepends=True) if rel in new else []
        except UnicodeDecodeError as exc:
            raise PatchError(f"binary file cannot be patched: {rel}") from exc
        if old_text == new_text:
            continue
        for lines in (old_text, new_text):
            if lines and not lines[-1].endswith("\n"):
                lines[-1] += "\n"
        header = f"diff --git a/{rel} b/{rel}\n"
        if rel not in base:
            header += "new file mode 100644\n"
        elif rel not in new:
            header += "deleted file mode 100644\n"
        diff = difflib.unified_diff(old_text, new_text,
                                    fromfile=f"a/{rel}" if rel in base else "/dev/null",
                                    tofile=f"b/{rel}" if rel in new else "/dev/null")
        chunks.append(header + "".join(diff))
    return "".join(chunks)


def apply_patch(directory: Path, patch: str) -> None:
    """Apply a patch inside directory with `git apply` (checked first, so a bad patch changes nothing)."""
    if not patch.strip():
        return
    directory = Path(directory).resolve()
    # Inside an enclosing git repository, `git apply` resolves paths from that repository's root and silently
    # skips files outside the current directory. Stop repository discovery at the parent so the directory is
    # always treated as a plain tree.
    env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(directory.parent)}
    env.pop("GIT_DIR", None)
    env.pop("GIT_WORK_TREE", None)
    expected = set(changed_files(patch))
    for args in (["--check"], []):
        proc = subprocess.run(["git", "apply", "-p1", "--whitespace=nowarn", "--verbose", *args, "-"],
                              cwd=directory, input=patch, capture_output=True, text=True, env=env)
        if proc.returncode != 0:
            raise PatchError(f"patch does not apply in {directory}: {proc.stderr.strip()}")
    for rel, change in changed_files(patch).items():
        exists = (directory / rel).exists()
        if (change == "deleted") == exists:
            raise PatchError(f"patch reported success but {rel} was not {change} in {directory}")
    if not expected:
        raise PatchError("patch touches no files")


def changed_files(patch: str) -> dict[str, str]:
    """Path -> 'added' | 'modified' | 'deleted' for every file the patch touches."""
    out: dict[str, str] = {}
    current_old = None
    for line in patch.splitlines():
        if line.startswith("rename from "):
            out[line[len("rename from "):].strip()] = "deleted"
        elif line.startswith("rename to ") or line.startswith("copy to "):
            out[line.split(" to ", 1)[1].strip()] = "added"
        elif line.startswith("--- "):
            current_old = line[4:].strip()
        elif line.startswith("+++ "):
            new = line[4:].strip()
            if new == "/dev/null":
                out[current_old[2:]] = "deleted"
            elif out.get(new[2:]) != "added":  # a rename/copy target stays "added"
                out[new[2:]] = "added" if current_old == "/dev/null" else "modified"
    return out


def added_lines(patch: str) -> dict[str, list[int]]:
    """Path -> line numbers (in the new file) of every line the patch adds."""
    out: dict[str, list[int]] = {}
    current: str | None = None
    line_no = old_left = new_left = 0
    for line in patch.splitlines():
        if old_left == 0 and new_left == 0:  # between hunks: headers only
            if line.startswith("+++ "):
                target = line[4:].strip()
                current = None if target == "/dev/null" else target[2:]
                continue
            match = _HUNK_FULL.match(line)
            if match:
                old_left = int(match.group(2)) if match.group(2) is not None else 1
                line_no = int(match.group(3))
                new_left = int(match.group(4)) if match.group(4) is not None else 1
            continue
        if line.startswith("\\"):  # "\ No newline at end of file"
            continue
        if line.startswith("+"):
            if current is not None:
                out.setdefault(current, []).append(line_no)
            line_no += 1
            new_left -= 1
        elif line.startswith("-"):
            old_left -= 1
        else:  # context, including an empty line whose leading space was stripped
            line_no += 1
            old_left -= 1
            new_left -= 1
    return out


def added_text(patch: str) -> list[str]:
    """The text of every added line (without the leading '+')."""
    return [line[1:] for line in patch.splitlines() if line.startswith("+") and not line.startswith("+++")]
