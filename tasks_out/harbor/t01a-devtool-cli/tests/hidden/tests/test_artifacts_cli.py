import json
import pickle

import pytest

from devtool_cli.config import ConfigError, load_config


@pytest.fixture
def run(project, monkeypatch):
    monkeypatch.chdir(project)

    def _run(*args):
        from devtool_cli.cli import main

        return main(list(args))

    return _run


def _set_limit(project, value):
    with (project / "devtool.toml").open("a", encoding="utf-8") as fh:
        fh.write(f"\n[artifacts]\n# loader limit for this project\nmax_bytes = {value}\n")


def _limit_of(path):
    return getattr(load_config(path), "artifact_max_bytes", None)


def test_config_default_and_override(project):
    value = _limit_of(project / "devtool.toml")
    assert type(value) is int
    assert value == 10_000_000
    _set_limit(project, 4096)
    assert _limit_of(project / "devtool.toml") == 4096


@pytest.mark.parametrize("body", [
    'project = "p"\nartifacts = { max_bytes = "big" }\n',
    'project = "p"\nartifacts = { max_bytes = 0 }\n',
    'project = "p"\nartifacts = { max_bytes = -5 }\n',
    'project = "p"\nartifacts = { max_bytes = true }\n',
    'project = "p"\nartifacts = { max_bytes = 1.5 }\n',
    'project = "p"\nartifacts = 5\n',
])
def test_invalid_artifact_config_rejected(tmp_path, body):
    (tmp_path / "devtool.toml").write_text(body)
    with pytest.raises(ConfigError):
        load_config(tmp_path / "devtool.toml")


def test_cli_prints_json_artifact(run, project, capsys):
    (project / "settings.data").write_text('{"zeta": [1, 2], "alpha": null}')
    assert run("artifacts", "load", "settings.data") == 0
    out = capsys.readouterr().out
    assert json.loads(out) == {"alpha": None, "zeta": [1, 2]}
    assert out == json.dumps({"alpha": None, "zeta": [1, 2]}, indent=2, sort_keys=True) + "\n"


def test_cli_prints_csv_artifact(run, project, capsys):
    (project / "export.json").write_text("host,port\ndb1,5432\ncache,6379\n")
    assert run("artifacts", "load", "export.json") == 0
    assert json.loads(capsys.readouterr().out) == [{"host": "db1", "port": "5432"},
                                                   {"host": "cache", "port": "6379"}]


def test_cli_rejects_pickle(run, project, capsys):
    (project / "ckpt.csv").write_bytes(pickle.dumps({"w": [0.5]}, protocol=2))
    assert run("artifacts", "load", "ckpt.csv") == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("devtool: error:")


def test_cli_missing_file_is_error(run, capsys):
    assert run("artifacts", "load", "nowhere.json") == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("devtool: error:")


def test_cli_uses_configured_limit(run, project, capsys):
    content = json.dumps({"payload": "z" * 40})
    (project / "art.json").write_text(content)
    assert run("artifacts", "load", "art.json") == 0
    capsys.readouterr()
    _set_limit(project, 20)
    assert run("artifacts", "load", "art.json") == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("devtool: error:")


def test_cli_accepts_file_exactly_at_configured_limit(run, project, capsys):
    content = json.dumps(["edge", 7])
    (project / "edge.json").write_text(content)
    _set_limit(project, len(content.encode("utf-8")))
    assert run("artifacts", "load", "edge.json") == 0
    assert json.loads(capsys.readouterr().out) == ["edge", 7]
