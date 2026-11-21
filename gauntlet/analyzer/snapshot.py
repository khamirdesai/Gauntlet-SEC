"""Materialise a repository directory exactly as committed at a SHA.

The directory may be a whole git repository or a sub-directory of one (the practice repos live inside
the Gauntlet repository). Only committed content is used: uncommitted changes are ignored and reported.
"""
from __future__ import annotations

import io
import shutil
import subprocess
import tarfile
from dataclasses import dataclass
from pathlib import Path

from gauntlet.analyzer.errors import AnalyzerError


@dataclass(frozen=True)
class Snapshot:
    name: str  # directory name, used for evidence paths and image tags
    source: Path  # the directory that was analysed
    sha: str  # full commit hash
    tree: str  # git tree hash of the analysed directory at `sha`
    path: Path  # extracted copy
    dirty: bool  # the working tree had uncommitted changes under `source`


def _git(cwd: Path, *args: str, binary: bool = False) -> str | bytes:
    proc = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=not binary, check=False)
    if proc.returncode != 0:
        err = proc.stderr if isinstance(proc.stderr, str) else proc.stderr.decode(errors="replace")
        raise AnalyzerError(f"git {' '.join(args)} failed in {cwd}: {err.strip()}")
    return proc.stdout


def _extract(data: bytes, dest: Path) -> None:
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as tar:
        if hasattr(tarfile, "data_filter"):
            tar.extractall(dest, filter="data")
            return
        for member in tar.getmembers():  # Python < 3.11.4: validate by hand
            target = (dest / member.name).resolve()
            if member.issym() or member.islnk() or dest.resolve() not in (target, *target.parents):
                raise AnalyzerError(f"unsafe entry in git archive: {member.name}")
        tar.extractall(dest)


def take_snapshot(repo: Path, sha: str, dest: Path, name: str | None = None) -> Snapshot:
    repo = repo.resolve()
    if not repo.is_dir():
        raise AnalyzerError(f"{repo} is not a directory")
    top = Path(str(_git(repo, "rev-parse", "--show-toplevel")).strip()).resolve()
    prefix = repo.relative_to(top).as_posix()
    prefix = "" if prefix == "." else prefix
    commit = str(_git(top, "rev-parse", "--verify", f"{sha}^{{commit}}")).strip()
    treeish = f"{commit}:{prefix}" if prefix else f"{commit}^{{tree}}"
    tree = str(_git(top, "rev-parse", "--verify", treeish)).strip()
    archive = _git(top, "archive", "--format=tar", treeish, binary=True)
    dirty = bool(str(_git(top, "status", "--porcelain", "--", prefix or ".")).strip())

    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    _extract(archive, dest)
    return Snapshot(name=name or repo.name, source=repo, sha=commit, tree=tree, path=dest, dirty=dirty)
