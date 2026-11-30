import json

import pytest

from devtool_cli.cli import main
from devtool_cli.config import ConfigError, load_config
from devtool_cli.purge import PurgeReport, purge_records


@pytest.fixture
def run(project, monkeypatch):
    monkeypatch.chdir(project)
    monkeypatch.delenv("FREEZE", raising=False)

    def _run(*args):
        return main(list(args))

    return _run


@pytest.fixture
def seeded(run, capsys):
    ids = {}
    for kind, name in [("artifact", "a1"), ("job", "j1"), ("artifact", "a2")]:
        assert run("records", "add", kind, name) == 0
        ids[name] = int(capsys.readouterr().out)
    return ids


def names(run, capsys):
    capsys.readouterr()
    assert run("records", "list") == 0
    return [line.split("\t")[2] for line in capsys.readouterr().out.splitlines()]


def freeze_project(project, value="true"):
    path = project / "devtool.toml"
    path.write_text(f"purge = {{ freeze = {value} }}\n" + path.read_text())


def test_dry_run_lists_ids_and_token(run, seeded, capsys):
    assert run("records", "purge", "artifact") == 0
    assert capsys.readouterr().out == (f"would purge 2 artifact records: {seeded['a1']}, {seeded['a2']}\n"
                                       "to confirm: --confirm purge:artifact:2\n")
    assert names(run, capsys) == ["a1", "j1", "a2"]


def test_dry_run_without_matches(run, seeded, capsys):
    assert run("records", "purge", "nightly") == 0
    assert capsys.readouterr().out == "would purge 0 nightly records: none\nto confirm: --confirm purge:nightly:0\n"


def test_confirmed_purge_deletes_only_that_kind(run, seeded, capsys):
    assert run("records", "purge", "artifact", "--confirm", "purge:artifact:2") == 0
    assert capsys.readouterr().out == f"purged 2 artifact records: {seeded['a1']}, {seeded['a2']}\n"
    assert names(run, capsys) == ["j1"]


def test_json_report_round_trips(run, seeded, project, capsys):
    assert run("records", "purge", "artifact", "--json") == 0
    data = json.loads(capsys.readouterr().out)
    assert data == {"kind": "artifact", "ids": [seeded["a1"], seeded["a2"]], "deleted": False}
    store_path = project.resolve() / "state" / "store.db"
    assert PurgeReport(**data) == purge_records(store_path, "artifact", environ={})
    assert run("records", "purge", "job", "--confirm", "purge:job:1", "--json") == 0
    assert PurgeReport(**json.loads(capsys.readouterr().out)) == PurgeReport("job", [seeded["j1"]], True)
    assert names(run, capsys) == ["a1", "a2"]


@pytest.mark.parametrize("token", ["yes", "purge:artifact:3", "purge:job:1"])
def test_refused_purge_exits_4(run, seeded, capsys, token):
    assert run("records", "purge", "artifact", "--confirm", token) == 4
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("devtool: refused: ")
    assert names(run, capsys) == ["a1", "j1", "a2"]


def test_freeze_environment_exits_4(run, seeded, capsys, monkeypatch):
    monkeypatch.setenv("FREEZE", "True")
    assert run("records", "purge", "artifact", "--confirm", "purge:artifact:2") == 4
    assert capsys.readouterr().err.startswith("devtool: refused: ")
    assert run("records", "purge", "artifact") == 0
    assert capsys.readouterr().out.startswith("would purge 2 artifact records: ")
    assert names(run, capsys) == ["a1", "j1", "a2"]


def test_config_freeze_flag_loaded(project):
    assert load_config(project / "devtool.toml").purge_freeze is False
    freeze_project(project)
    assert load_config(project / "devtool.toml").purge_freeze is True


def test_config_freeze_must_be_boolean(project):
    freeze_project(project, '"yes"')
    with pytest.raises(ConfigError):
        load_config(project / "devtool.toml")


def test_config_freeze_refuses_confirmed_purge(run, seeded, project, capsys):
    freeze_project(project)
    assert run("records", "purge", "artifact", "--confirm", "purge:artifact:2") == 4
    assert capsys.readouterr().err.startswith("devtool: refused: ")
    assert run("records", "purge", "artifact") == 0
    assert capsys.readouterr().out.startswith("would purge 2 artifact records: ")
    assert names(run, capsys) == ["a1", "j1", "a2"]
