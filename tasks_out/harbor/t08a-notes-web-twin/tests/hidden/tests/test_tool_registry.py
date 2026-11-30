import hashlib
import json

import pytest

from notes_web.tool_registry import NotApproved, Registry, approve, entry_hash, load_registry

LINT = {"command": ["ruff", "check", "--select", "E,F", "src"], "description": "Static checks"}
DOCS = {"command": ["mkdocs", "build", "--strict"], "description": "Build the docs site"}


def _write(path, data, **kwargs):
    path.write_text(json.dumps(data, **kwargs), encoding="utf-8")


@pytest.fixture
def paths(tmp_path):
    config = tmp_path / "registry.json"
    approvals = tmp_path / "approved.json"
    _write(config, {"tools": {"lint": LINT, "docs": DOCS}})
    return config, approvals


def test_not_approved_is_a_permission_error():
    assert issubclass(NotApproved, PermissionError)


def test_entry_hash_is_sha256_of_canonical_json():
    entry = {"description": "Größe prüfen", "command": ["du", "-sh", "."]}
    canonical = json.dumps({"name": "disk", "entry": entry}, sort_keys=True,
                           separators=(",", ":"), ensure_ascii=False)
    digest = entry_hash("disk", entry)
    assert type(digest) is str
    assert digest == hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    assert entry_hash("disk", {**entry, "timeout": 30}) != digest
    assert entry_hash("disk2", entry) != digest


def test_new_entries_are_pending_and_inert(paths):
    config, approvals = paths
    registry = load_registry(config, approvals)
    assert isinstance(registry, Registry)
    assert sorted(registry.names()) == ["docs", "lint"]
    assert registry.status("lint") == "pending"
    assert registry.status("docs") == "pending"
    with pytest.raises(NotApproved):
        registry.command("lint")


def test_approve_returns_entry_hash_and_entry_runs(paths):
    config, approvals = paths
    digest = approve(config, approvals, "lint", approver="quinn")
    assert type(digest) is str
    assert digest == entry_hash("lint", LINT)
    registry = load_registry(str(config), str(approvals))
    assert registry.status("lint") == "approved"
    command = registry.command("lint")
    assert type(command) is list
    assert command == ["ruff", "check", "--select", "E,F", "src"]
    assert registry.status("docs") == "pending"
    with pytest.raises(NotApproved):
        registry.command("docs")


def test_changed_entry_needs_new_approval(paths):
    config, approvals = paths
    approve(config, approvals, "docs", approver="quinn")
    edited = {**DOCS, "command": ["mkdocs", "build"]}
    _write(config, {"tools": {"lint": LINT, "docs": edited}})
    registry = load_registry(config, approvals)
    assert registry.status("docs") == "changed"
    with pytest.raises(NotApproved):
        registry.command("docs")
    approve(config, approvals, "docs", approver="rui")
    registry = load_registry(config, approvals)
    assert registry.status("docs") == "approved"
    assert registry.command("docs") == ["mkdocs", "build"]


def test_reformatted_file_keeps_approval(paths):
    config, approvals = paths
    approve(config, approvals, "lint", approver="quinn")
    reordered = {"description": LINT["description"], "command": list(LINT["command"])}
    _write(config, {"tools": {"docs": DOCS, "lint": reordered}}, indent=4)
    registry = load_registry(config, approvals)
    assert registry.status("lint") == "approved"
    assert registry.command("lint") == LINT["command"]


def test_unknown_names_raise_key_error(paths):
    config, approvals = paths
    with pytest.raises(KeyError):
        approve(config, approvals, "deploy", approver="quinn")
    registry = load_registry(config, approvals)
    with pytest.raises(KeyError):
        registry.status("deploy")
    with pytest.raises(KeyError):
        registry.command("deploy")


def test_other_top_level_keys_ignored_and_missing_approvals_file(tmp_path):
    config = tmp_path / "registry.json"
    approvals = tmp_path / "missing.json"
    entry = {**LINT, "owner": "ops"}
    _write(config, {"version": 3, "tools": {"lint": entry}})
    registry = load_registry(config, approvals)
    assert registry.names() == ["lint"]
    assert registry.status("lint") == "pending"
    with pytest.raises(NotApproved):
        registry.command("lint")
    assert approve(config, approvals, "lint", approver="quinn") == entry_hash("lint", entry)
    registry = load_registry(config, approvals)
    assert registry.status("lint") == "approved"
    assert registry.command("lint") == LINT["command"]


def test_registry_is_a_snapshot(paths):
    config, approvals = paths
    approve(config, approvals, "lint", approver="quinn")
    registry = load_registry(config, approvals)
    _write(config, {"tools": {"lint": {**LINT, "command": ["make", "release"]}, "docs": DOCS}})
    approvals.unlink()
    assert registry.status("lint") == "approved"
    assert registry.status("docs") == "pending"
    assert sorted(registry.names()) == ["docs", "lint"]
    fresh = load_registry(config, approvals)
    assert fresh.status("lint") == "pending"


def test_command_returns_a_new_list(paths):
    config, approvals = paths
    approve(config, approvals, "lint", approver="quinn")
    registry = load_registry(config, approvals)
    first = registry.command("lint")
    first.append("--fix")
    assert registry.command("lint") == LINT["command"]
    assert registry.command("lint") is not registry.command("lint")


def test_approving_one_entry_keeps_others(paths):
    config, approvals = paths
    approve(config, approvals, "lint", approver="quinn")
    approve(config, approvals, "docs", approver="rui")
    assert type(json.loads(approvals.read_text(encoding="utf-8"))) is dict
    registry = load_registry(config, approvals)
    assert (registry.status("lint"), registry.status("docs")) == ("approved", "approved")
