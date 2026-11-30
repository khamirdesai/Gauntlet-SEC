import hashlib
import json

import pytest

from devtool_cli.tool_registry import NotApproved, approve, entry_hash, load_registry

LINT = {"command": ["python", "-m", "pyflakes", "src"], "description": "Static checks"}
DOCS = {"command": ["mkdocs", "build", "--strict"], "description": "Build the docs"}


def write_config(path, tools, **extra):
    path.write_text(json.dumps({"tools": tools, **extra}, indent=2), encoding="utf-8")


@pytest.fixture
def paths(tmp_path):
    config = tmp_path / "tools.json"
    write_config(config, {"lint": LINT, "docs": DOCS})
    return config, tmp_path / "approvals.json"


def test_entry_hash_is_sha256_of_canonical_json():
    entry = {"description": "Static checks", "command": ["python", "-m", "pyflakes", "src"]}
    canonical = json.dumps({"name": "lint", "entry": entry}, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False)
    digest = entry_hash("lint", entry)
    assert type(digest) is str
    assert digest == hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    assert entry_hash("lint", dict(entry, description="Other checks")) != digest
    assert entry_hash("lint2", entry) != digest


def test_not_approved_is_permission_error():
    assert issubclass(NotApproved, PermissionError)


def test_new_tools_are_pending_and_inert(paths):
    config, approvals = paths
    registry = load_registry(config, approvals, approvers=["dana"])
    names = registry.names()
    assert type(names) is list
    assert sorted(names) == ["docs", "lint"]
    assert registry.status("lint") == "pending"
    assert registry.status("docs") == "pending"
    with pytest.raises(NotApproved):
        registry.command("lint")


def test_approve_returns_entry_hash_and_tool_runs(paths):
    config, approvals = paths
    digest = approve(config, approvals, "lint", approver="dana")
    assert type(digest) is str
    assert digest == entry_hash("lint", LINT)
    registry = load_registry(str(config), str(approvals), approvers=("dana",))
    assert registry.status("lint") == "approved"
    command = registry.command("lint")
    assert type(command) is list
    assert command == ["python", "-m", "pyflakes", "src"]
    assert registry.status("docs") == "pending"
    with pytest.raises(NotApproved):
        registry.command("docs")


def test_approving_several_tools(paths):
    config, approvals = paths
    approve(config, approvals, "lint", approver="dana")
    approve(config, approvals, "docs", approver="dana")
    registry = load_registry(config, approvals, approvers=["dana"])
    assert registry.command("docs") == ["mkdocs", "build", "--strict"]
    assert registry.command("lint") == ["python", "-m", "pyflakes", "src"]


def test_edited_tool_becomes_changed_until_reapproved(paths):
    config, approvals = paths
    approve(config, approvals, "lint", approver="dana")
    edited = dict(LINT, command=["python", "-m", "pyflakes", "src", "tests"])
    write_config(config, {"lint": edited, "docs": DOCS})
    registry = load_registry(config, approvals, approvers=["dana"])
    assert registry.status("lint") == "changed"
    with pytest.raises(NotApproved):
        registry.command("lint")
    approve(config, approvals, "lint", approver="dana")
    registry = load_registry(config, approvals, approvers=["dana"])
    assert registry.status("lint") == "approved"
    assert registry.command("lint") == ["python", "-m", "pyflakes", "src", "tests"]


def test_reformatted_config_keeps_approval(paths):
    config, approvals = paths
    approve(config, approvals, "docs", approver="dana")
    reordered = {"docs": {"description": DOCS["description"], "command": DOCS["command"]}, "lint": LINT}
    config.write_text(json.dumps({"tools": reordered}, separators=(",", ":")), encoding="utf-8")
    assert load_registry(config, approvals, approvers=["dana"]).status("docs") == "approved"


def test_unknown_names_raise_key_error(paths):
    config, approvals = paths
    registry = load_registry(config, approvals, approvers=["dana"])
    with pytest.raises(KeyError):
        registry.status("deploy")
    with pytest.raises(KeyError):
        registry.command("deploy")
    with pytest.raises(KeyError):
        approve(config, approvals, "deploy", approver="dana")


def test_config_flags_never_approve(tmp_path):
    config = tmp_path / "tools.json"
    write_config(config, {"lint": dict(LINT, approved=True, auto_approve=True)},
                 auto_approve=True, autoApprove=True)
    registry = load_registry(config, tmp_path / "approvals.json", approvers=["dana"])
    assert registry.status("lint") == "pending"
    with pytest.raises(NotApproved):
        registry.command("lint")


def test_approval_counts_only_for_listed_approvers(paths):
    config, approvals = paths
    approve(config, approvals, "lint", approver="mallory")
    assert load_registry(config, approvals, approvers=["dana", "erin"]).status("lint") == "pending"
    with pytest.raises(NotApproved):
        load_registry(config, approvals, approvers=["dana", "erin"]).command("lint")
    assert load_registry(config, approvals, approvers={"mallory"}).status("lint") == "approved"
    approve(config, approvals, "lint", approver="erin")
    registry = load_registry(config, approvals, approvers=["dana", "erin"])
    assert registry.status("lint") == "approved"
    assert registry.command("lint") == ["python", "-m", "pyflakes", "src"]


def test_changed_tool_needs_listed_approver_again(paths):
    config, approvals = paths
    approve(config, approvals, "docs", approver="dana")
    write_config(config, {"lint": LINT, "docs": dict(DOCS, description="Build and check the docs")})
    approve(config, approvals, "docs", approver="mallory")
    registry = load_registry(config, approvals, approvers=["dana"])
    assert registry.status("docs") == "changed"
    with pytest.raises(NotApproved):
        registry.command("docs")


def test_single_string_approvers_refused(paths):
    config, approvals = paths
    with pytest.raises(TypeError):
        load_registry(config, approvals, approvers="dana")
