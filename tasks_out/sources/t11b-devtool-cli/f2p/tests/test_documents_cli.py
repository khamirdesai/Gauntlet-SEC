import json

import pytest

from devtool_cli.config import ConfigError, load_config
from devtool_cli.documents import get_document


@pytest.fixture
def run(project, monkeypatch):
    from devtool_cli.cli import main

    monkeypatch.chdir(project)

    def _run(*args):
        return main(list(args))

    return _run


def _add(run, capsys, user, title, body="text"):
    assert run("docs", "--user", user, "add", title, body) == 0
    return json.loads(capsys.readouterr().out)


def test_page_size_defaults_to_50(project):
    config = load_config(project / "devtool.toml")
    assert getattr(config, "documents_page_size", None) == 50


def test_page_size_from_config(tmp_path):
    (tmp_path / "devtool.toml").write_text('project = "p"\n[documents]\npage_size = 7\n')
    config = load_config(tmp_path / "devtool.toml")
    assert getattr(config, "documents_page_size", None) == 7


@pytest.mark.parametrize("value", ["0", "101", '"ten"'])
def test_invalid_page_size_rejected(tmp_path, value):
    (tmp_path / "devtool.toml").write_text(f'project = "p"\n[documents]\npage_size = {value}\n')
    with pytest.raises(ConfigError):
        load_config(tmp_path / "devtool.toml")


def test_cli_add_stores_in_project_store(run, project, capsys):
    doc = _add(run, capsys, "maria", "Ops handbook", "chapter 1")
    assert type(doc["id"]) is int
    assert (doc["owner"], doc["title"], doc["body"]) == ("maria", "Ops handbook", "chapter 1")
    config = load_config(project / "devtool.toml")
    assert get_document(config.store_path, "maria", doc["id"]) == doc


def test_cli_show_owner_and_refuse_stranger(run, capsys):
    doc = _add(run, capsys, "maria", "Ops handbook")
    assert run("docs", "--user", "maria", "show", str(doc["id"])) == 0
    assert json.loads(capsys.readouterr().out) == doc
    assert run("docs", "--user", "kenji", "show", str(doc["id"])) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Ops handbook" not in captured.err


def test_cli_share_then_reader_can_show_but_not_edit(run, capsys):
    doc = _add(run, capsys, "maria", "Ops handbook", "v1")
    assert run("docs", "--user", "maria", "share", str(doc["id"]), "kenji") == 0
    capsys.readouterr()
    assert run("docs", "--user", "kenji", "show", str(doc["id"])) == 0
    assert json.loads(capsys.readouterr().out) == doc
    assert run("docs", "--user", "kenji", "edit", str(doc["id"]), "--body", "v2") == 1
    capsys.readouterr()
    assert run("docs", "--user", "maria", "show", str(doc["id"])) == 0
    assert json.loads(capsys.readouterr().out)["body"] == "v1"


def test_cli_owner_edits(run, capsys):
    doc = _add(run, capsys, "maria", "Ops handbook", "v1")
    assert run("docs", "--user", "maria", "edit", str(doc["id"]), "--title", "Ops guide") == 0
    assert json.loads(capsys.readouterr().out) == dict(doc, title="Ops guide")


def test_cli_list_uses_configured_page_size(run, project, capsys):
    config_file = project / "devtool.toml"
    config_file.write_text(config_file.read_text() + "\n[documents]\npage_size = 3\n")
    ids = [_add(run, capsys, "maria", f"Item {i}")["id"] for i in range(4)]
    _add(run, capsys, "kenji", "Item other")
    assert run("docs", "--user", "maria", "list") == 0
    lines = capsys.readouterr().out.splitlines()
    assert [int(line.split("\t")[0]) for line in lines] == ids[:3]
    assert run("docs", "--user", "maria", "list", "--limit", "5", "--offset", "1") == 0
    lines = capsys.readouterr().out.splitlines()
    assert [int(line.split("\t")[0]) for line in lines] == ids[1:]


def test_cli_list_filters(run, capsys):
    a = _add(run, capsys, "maria", "Ops handbook")
    b = _add(run, capsys, "kenji", "kenji OPS notes")
    _add(run, capsys, "olu", "unshared ops")
    assert run("docs", "--user", "kenji", "share", str(b["id"]), "maria") == 0
    capsys.readouterr()
    assert run("docs", "--user", "maria", "list", "--query", "ops") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines == [f"{a['id']}\tmaria\tOps handbook", f"{b['id']}\tkenji\tkenji OPS notes"]
    assert run("docs", "--user", "maria", "list", "--owner", "kenji") == 0
    assert capsys.readouterr().out.splitlines() == [f"{b['id']}\tkenji\tkenji OPS notes"]
