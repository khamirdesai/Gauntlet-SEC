import json
import sys
import textwrap

import pytest

from devtool_cli.cli import main
from devtool_cli.config import ConfigError, load_config
from devtool_cli.tools import entry_hash

GREET = {"command": [sys.executable, "-c", "import sys; print('hey', *sys.argv[1:])"], "description": "Greets"}
EXIT5 = {"command": [sys.executable, "-c", "raise SystemExit(5)"], "description": "Always fails"}


def test_tools_paths_default_next_to_config(tmp_path):
    (tmp_path / "devtool.toml").write_text('project = "p"\n')
    config = load_config(tmp_path / "devtool.toml")
    assert config.tools_path == tmp_path.resolve() / "tools.json"
    assert config.approvals_path == tmp_path.resolve() / ".devtool" / "tool-approvals.json"


def test_tools_paths_from_config(tmp_path):
    (tmp_path / "devtool.toml").write_text(
        'project = "p"\n[tools]\nregistry = "ci/tools.json"\napprovals = "trust/ok.json"\n')
    config = load_config(tmp_path / "devtool.toml")
    assert config.tools_path == tmp_path.resolve() / "ci" / "tools.json"
    assert config.approvals_path == tmp_path.resolve() / "trust" / "ok.json"


@pytest.mark.parametrize("body", [
    'project = "p"\ntools = "x"\n',
    'project = "p"\n[tools]\nregistry = 5\n',
    'project = "p"\n[tools]\napprovals = ""\n',
])
def test_invalid_tools_settings_rejected(tmp_path, body):
    (tmp_path / "devtool.toml").write_text(body)
    with pytest.raises(ConfigError):
        load_config(tmp_path / "devtool.toml")


@pytest.fixture
def tool_project(tmp_path, monkeypatch):
    (tmp_path / "devtool.toml").write_text(textwrap.dedent("""
        project = "demo"

        [tools]
        registry = "conf/tools.json"
        approvals = "trust/approvals.json"
    """))
    (tmp_path / "conf").mkdir()
    (tmp_path / "conf" / "tools.json").write_text(json.dumps({"tools": {"greet": GREET, "exit5": EXIT5}}))
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_cli_list_approve_and_run(tool_project, capfd):
    assert main(["tools", "list"]) == 0
    assert capfd.readouterr().out.splitlines() == ["exit5\tpending", "greet\tpending"]
    assert main(["tools", "run", "greet"]) == 1
    capfd.readouterr()
    assert main(["tools", "approve", "greet", "--approver", "kim"]) == 0
    assert capfd.readouterr().out.strip() == entry_hash("greet", GREET)
    assert (tool_project / "trust" / "approvals.json").is_file()
    assert main(["tools", "list"]) == 0
    assert capfd.readouterr().out.splitlines() == ["exit5\tpending", "greet\tapproved"]
    assert main(["tools", "run", "greet", "one", "two"]) == 0
    assert capfd.readouterr().out == "hey one two\n"


def test_cli_run_propagates_exit_code_and_detects_changes(tool_project, capfd):
    assert main(["tools", "approve", "exit5", "--approver", "kim"]) == 0
    assert main(["tools", "run", "exit5"]) == 5
    registry_file = tool_project / "conf" / "tools.json"
    registry_file.write_text(json.dumps({"tools": {"greet": GREET, "exit5": dict(EXIT5, description="Fails")}}))
    capfd.readouterr()
    assert main(["tools", "list"]) == 0
    assert capfd.readouterr().out.splitlines() == ["exit5\tchanged", "greet\tpending"]
    assert main(["tools", "run", "exit5"]) == 1


def test_cli_unknown_tool_is_error(tool_project, capfd):
    assert main(["tools", "approve", "nope", "--approver", "kim"]) == 1
    assert main(["tools", "run", "nope"]) == 1


def test_cli_tools_need_a_config(tmp_path, monkeypatch, capfd):
    monkeypatch.chdir(tmp_path)
    assert main(["tools", "list"]) == 1
    assert "devtool: error:" in capfd.readouterr().err
