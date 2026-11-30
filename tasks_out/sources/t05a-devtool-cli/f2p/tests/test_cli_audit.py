import logging

import pytest

from devtool_cli.cli import main
from devtool_cli.config import ConfigError, load_config

AUDIT_LOGGER = "devtool.audit"


@pytest.fixture
def cli(project, monkeypatch, caplog):
    monkeypatch.chdir(project)
    caplog.set_level(logging.INFO, logger=AUDIT_LOGGER)
    return lambda *args: main(list(args))


def _audit_lines(caplog):
    return [r.getMessage() for r in caplog.records if r.name == AUDIT_LOGGER]


def test_audit_enabled_by_default(project):
    assert load_config(project / "devtool.toml").audit is True


def test_audit_can_be_disabled(tmp_path):
    (tmp_path / "devtool.toml").write_text('project = "p"\naudit = { enabled = false }\n')
    assert load_config(tmp_path / "devtool.toml").audit is False


@pytest.mark.parametrize("body", [
    'project = "p"\naudit = "off"\n',
    'project = "p"\n[audit]\nenabled = "no"\n',
])
def test_invalid_audit_config_rejected(tmp_path, body):
    (tmp_path / "devtool.toml").write_text(body)
    with pytest.raises(ConfigError):
        load_config(tmp_path / "devtool.toml")


def test_hooks_run_is_audited_with_redacted_metadata(cli, caplog, capsys):
    fake = "ghp_" + "CliOnlyFake0042xyz"
    assert cli("hooks", "run", "pre-release", "--meta", "version=4.5", "--meta", f"api_token={fake}") == 0
    assert capsys.readouterr().out == "pre-release 4.5\n"
    lines = _audit_lines(caplog)
    assert len(lines) == 1
    assert "hooks.run" in lines[0] and "pre-release" in lines[0] and "4.5" in lines[0]
    assert fake not in lines[0] and "***" in lines[0]


def test_hooks_run_audit_records_exit_status(cli, caplog):
    assert cli("hooks", "run", "fail") == 3
    lines = _audit_lines(caplog)
    assert len(lines) == 1
    assert "hooks.run" in lines[0] and "fail" in lines[0] and "3" in lines[0]


def test_record_commands_are_audited(cli, caplog, capsys):
    assert cli("records", "add", "release", "r-77") == 0
    rid = int(capsys.readouterr().out)
    assert cli("records", "delete", str(rid)) == 0
    assert cli("records", "delete", str(rid)) == 1
    assert cli("purge", "--kind", "release", "--older-than", "10") == 0
    lines = _audit_lines(caplog)
    assert len(lines) == 4
    assert "records.add" in lines[0] and "release" in lines[0] and "r-77" in lines[0]
    assert "records.delete" in lines[1] and "ok" in lines[1]
    assert "records.delete" in lines[2] and "missing" in lines[2]
    assert "records.purge" in lines[3] and "release" in lines[3]


def test_disabled_audit_logs_nothing(project, cli, caplog, capsys):
    config_file = project / "devtool.toml"
    config_file.write_text("audit = { enabled = false }\n" + config_file.read_text())
    assert load_config(config_file).audit is False
    assert cli("records", "add", "release", "r-78") == 0
    assert int(capsys.readouterr().out) >= 1
    assert cli("hooks", "run", "pre-release") == 0
    assert _audit_lines(caplog) == []
