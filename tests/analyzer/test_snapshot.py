"""Snapshots contain exactly the committed tree at the requested SHA."""
import subprocess

import pytest

from gauntlet.analyzer.errors import AnalyzerError
from gauntlet.analyzer.snapshot import take_snapshot

from .conftest import git_commit, write_tree


def test_snapshot_of_whole_repo_at_older_commit(git_repo, tmp_path):
    root, first = git_repo({"a.py": "VERSION = 1\n"})
    write_tree(root, {"a.py": "VERSION = 2\n", "b.py": "NEW = True\n"})
    git_commit(root, "second")
    snap = take_snapshot(root, first, tmp_path / "snap")
    assert (snap.path / "a.py").read_text() == "VERSION = 1\n"
    assert not (snap.path / "b.py").exists()
    assert snap.sha == first and len(snap.sha) == 40
    assert snap.tree == subprocess.run(["git", "-C", str(root), "rev-parse", f"{first}^{{tree}}"],
                                       capture_output=True, text=True).stdout.strip()
    assert snap.dirty is False


def test_snapshot_of_subdirectory_strips_prefix(git_repo, tmp_path):
    root, sha = git_repo({"outer.txt": "x", "sandbox/app/pkg/__init__.py": "", "sandbox/app/README.md": "hi"})
    snap = take_snapshot(root / "sandbox" / "app", "HEAD", tmp_path / "snap")
    assert sorted(p.relative_to(snap.path).as_posix() for p in snap.path.rglob("*") if p.is_file()) == [
        "README.md", "pkg/__init__.py"]
    assert snap.name == "app"
    assert snap.tree == subprocess.run(["git", "-C", str(root), "rev-parse", f"{sha}:sandbox/app"],
                                       capture_output=True, text=True).stdout.strip()


def test_uncommitted_changes_are_ignored_but_reported(git_repo, tmp_path):
    root, _ = git_repo({"a.py": "COMMITTED = True\n"})
    write_tree(root, {"a.py": "LOCAL_EDIT = True\n", "untracked.py": ""})
    snap = take_snapshot(root, "HEAD", tmp_path / "snap")
    assert (snap.path / "a.py").read_text() == "COMMITTED = True\n"
    assert not (snap.path / "untracked.py").exists()
    assert snap.dirty is True


def test_snapshot_replaces_previous_contents(git_repo, tmp_path):
    root, _ = git_repo({"a.py": ""})
    dest = tmp_path / "snap"
    dest.mkdir()
    (dest / "stale.txt").write_text("old")
    take_snapshot(root, "HEAD", dest)
    assert not (dest / "stale.txt").exists()


def test_unknown_commit_and_non_git_directory(git_repo, tmp_path):
    root, _ = git_repo({"a.py": ""})
    with pytest.raises(AnalyzerError, match="rev-parse"):
        take_snapshot(root, "0" * 40, tmp_path / "snap")
    plain = tmp_path / "plain"
    plain.mkdir()
    with pytest.raises(AnalyzerError):
        take_snapshot(plain, "HEAD", tmp_path / "snap2")
