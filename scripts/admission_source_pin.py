"""Verify a historical admission digest against immutable Git blobs, never executing archived code."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess


def _git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.PIPE)


def _names(root: Path, revision: str, paths: list[str]) -> list[str]:
    names = _git(root, "ls-tree", "-r", "--name-only", revision).decode().splitlines()
    return sorted(n for n in names if "__pycache__" not in n.split("/") and any(
        n == p or (n.startswith(p + "/") and n.endswith(".py")) for p in paths))


def digest(sources: dict[str, bytes], knobs: tuple) -> str:
    h = hashlib.sha256()
    for name, data in sorted(sources.items()):
        h.update(name.encode() + b"\0" + data + b"\0")
    return hashlib.sha256((h.hexdigest() + repr(knobs)).encode()).hexdigest()


def create(root: Path, out: Path, revision: str, paths: list[str], settings, expected: str) -> None:
    if out.exists():
        raise ValueError("Preserve existing admission source pins")
    revision = _git(root, "rev-parse", revision).decode().strip()
    sources = {n: _git(root, "show", revision + ":" + n) for n in _names(root, revision, paths)}
    knobs = tuple(getattr(settings, n) for n in ("coverage_min", "reference_reruns", "test_timeout_s", "base_image"))
    if not sources or digest(sources, knobs) != expected:
        raise ValueError("Historical Git sources do not match the recorded admission digest")
    out.mkdir(parents=True)
    for name, data in sources.items():
        path = out / "sources" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    manifest = {"schema_version": 1, "source_git_revision": revision, "digest_paths": paths,
        "validator_digest": expected, "files": {n: hashlib.sha256(v).hexdigest() for n, v in sources.items()},
        "scope": "Archived after submission from immutable Git blobs; exact recorded historical admission digest. "
                 "No current validation or new execution claim."}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


def verify(root: Path, directory: Path, paths: list[str], settings, expected: str) -> dict:
    manifest = json.loads((directory / "manifest.json").read_text())
    revision = manifest["source_git_revision"]
    if (manifest["schema_version"] != 1 or not re.fullmatch(r"[0-9a-f]{40}", revision)
            or manifest["digest_paths"] != paths or manifest["validator_digest"] != expected):
        raise ValueError("Historical admission pin identity/scope changed")
    names = _names(root, revision, paths)
    if not names or names != sorted(manifest["files"]):
        raise ValueError("Historical admission input file set changed")
    sources = {}
    for name in names:
        path = Path(name)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("Unsafe historical admission input path")
        archived = (directory / "sources" / path).read_bytes()
        if (hashlib.sha256(archived).hexdigest() != manifest["files"][name]
                or archived != _git(root, "show", revision + ":" + name)):
            raise ValueError("Historical admission source changed: " + name)
        sources[name] = archived
    knobs = tuple(getattr(settings, n) for n in ("coverage_min", "reference_reruns", "test_timeout_s", "base_image"))
    if digest(sources, knobs) != expected:
        raise ValueError("Historical admission validator digest/settings mismatch")
    return {"scope": "Historical admission source pin; no current execution",
            "source_git_revision": revision, "validator_digest": expected, "files": len(names)}
