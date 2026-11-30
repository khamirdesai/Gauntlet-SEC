import hashlib
import json

import pytest

from devtool_cli.tools import NotApproved, Registry, approve, entry_hash, load_registry

FMT = {"command": ["black", "--check", "src"], "description": "Check formatting"}
LINT = {"command": ["ruff", "check", "."], "description": "Lint the tree"}


def _write(path, data, **kwargs):
    path.write_text(json.dumps(data, **kwargs), encoding="utf-8")
    return path


@pytest.fixture
def files(tmp_path):
    config = _write(tmp_path / "tools.json", {"tools": {"fmt": FMT, "lint": LINT}})
    return config, tmp_path / "state" / "approvals.json"


def test_not_approved_is_permission_error():
    assert issubclass(NotApproved, PermissionError)


def test_entry_hash_is_sha256_of_canonical_json():
    entry = {"command": ["mypy", "--strict", "pkg"], "description": "Type check", "timeout": 30}
    canonical = json.dumps({"name": "types", "entry": entry}, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False)
    result = entry_hash("types", entry)
    assert type(result) is str
    assert result == hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    assert entry_hash("types", dict(entry, timeout=31)) != result


def test_new_entries_are_pending(files):
    config, approvals = files
    registry = load_registry(config, approvals)
    assert isinstance(registry, Registry)
    assert sorted(registry.names()) == ["fmt", "lint"]
    assert registry.status("fmt") == "pending"
    assert registry.status("lint") == "pending"
    with pytest.raises(NotApproved):
        registry.command("fmt")


def test_approve_returns_hash_and_approved_entry_runs(files):
    config, approvals = files
    digest = approve(config, approvals, "fmt", approver="dana")
    assert type(digest) is str
    assert digest == entry_hash("fmt", FMT)
    registry = load_registry(config, approvals)
    assert registry.status("fmt") == "approved"
    assert registry.status("lint") == "pending"
    command = registry.command("fmt")
    assert type(command) is list
    assert command == ["black", "--check", "src"]


def test_changed_entry_is_inert_until_approved_again(files):
    config, approvals = files
    approve(config, approvals, "lint", approver="dana")
    _write(config, {"tools": {"fmt": FMT, "lint": dict(LINT, command=["ruff", "check", ".", "--fix"])}})
    registry = load_registry(config, approvals)
    assert registry.status("lint") == "changed"
    with pytest.raises(NotApproved):
        registry.command("lint")
    approve(config, approvals, "lint", approver="sam")
    assert load_registry(config, approvals).command("lint") == ["ruff", "check", ".", "--fix"]


def test_reformatting_the_file_keeps_approval(files):
    config, approvals = files
    approve(config, approvals, "fmt", approver="dana")
    _write(config, {"tools": {"lint": LINT, "fmt": dict(reversed(list(FMT.items())))}}, indent=4)
    assert load_registry(config, approvals).status("fmt") == "approved"


def test_unknown_names_raise_key_error(files):
    config, approvals = files
    registry = load_registry(config, approvals)
    with pytest.raises(KeyError):
        registry.status("deploy")
    with pytest.raises(KeyError):
        registry.command("deploy")
    with pytest.raises(KeyError):
        approve(config, approvals, "deploy", approver="dana")


def test_top_level_auto_approve_is_ignored(tmp_path):
    config = _write(tmp_path / "tools.json",
                    {"auto_approve": True, "tools": {"cov": {"command": ["coverage", "report"], "description": "Coverage"}}})
    registry = load_registry(config, tmp_path / "missing.json")
    assert registry.status("cov") == "pending"
    with pytest.raises(NotApproved):
        registry.command("cov")


def test_registry_is_a_snapshot_and_commands_are_copies(files):
    config, approvals = files
    approve(config, approvals, "fmt", approver="dana")
    registry = load_registry(config, approvals)
    registry.command("fmt").append("--diff")
    approve(config, approvals, "lint", approver="dana")
    assert sorted(registry.names()) == ["fmt", "lint"]
    assert registry.status("lint") == "pending"
    with pytest.raises(NotApproved):
        registry.command("lint")
    assert registry.command("fmt") == ["black", "--check", "src"]
    assert registry.command("fmt") is not registry.command("fmt")
