import json
import time

import pytest

from devtool_cli.cli import main
from devtool_cli.config import ConfigError, load_config
from devtool_cli.tokens import list_tokens


@pytest.fixture
def run(project, monkeypatch):
    monkeypatch.chdir(project)
    monkeypatch.delenv("DEVTOOL_TOKEN", raising=False)

    def _run(*args):
        return main(list(args))

    return _run


def _out(capsys):
    return json.loads(capsys.readouterr().out)


def test_issue_check_and_revoke_through_cli(run, monkeypatch, capsys):
    assert run("tokens", "issue", "nadia", "--scope", "read", "--scope", "write") == 0
    issued = _out(capsys)
    assert type(issued["id"]) is int
    assert issued["token"].startswith("tok_")
    assert issued["scopes"] == ["read", "write"]
    monkeypatch.setenv("DEVTOOL_TOKEN", issued["token"])
    assert run("tokens", "check", "write") == 0
    info = _out(capsys)
    assert (info["id"], info["user"], info["scopes"], info["revoked"]) == (
        issued["id"], "nadia", ["read", "write"], False)
    assert "token" not in info
    assert run("tokens", "revoke", str(issued["id"])) == 0
    assert capsys.readouterr().out == f"revoked {issued['id']}\n"
    assert run("tokens", "check", "read") == 3
    assert capsys.readouterr().err == "devtool: error: token rejected\n"


def test_cli_tokens_are_read_only_by_default(run, monkeypatch, capsys):
    assert run("tokens", "issue", "ivan") == 0
    issued = _out(capsys)
    assert issued["scopes"] == ["read"]
    monkeypatch.setenv("DEVTOOL_TOKEN", issued["token"])
    assert run("tokens", "check", "read") == 0
    capsys.readouterr()
    assert run("tokens", "check", "write") == 3
    assert capsys.readouterr().err == "devtool: error: token rejected\n"


def test_list_json_round_trips_the_stored_tokens(run, project, capsys):
    assert run("tokens", "issue", "lena") == 0
    first = _out(capsys)
    assert run("tokens", "issue", "lena", "--scope", "write", "--ttl", "90") == 0
    second = _out(capsys)
    assert run("tokens", "revoke", str(first["id"])) == 0
    capsys.readouterr()
    assert run("tokens", "list", "lena") == 0
    out = capsys.readouterr().out
    rows = json.loads(out)
    stored = list_tokens(project / ".devtool" / "tokens.db", "lena")
    assert rows == [{"id": i.token_id, "user": i.user, "scopes": sorted(i.scopes), "expires_at": i.expires_at,
                     "revoked": i.revoked} for i in stored]
    assert [r["id"] for r in rows] == [first["id"], second["id"]]
    assert [r["revoked"] for r in rows] == [True, False]
    assert rows[1]["scopes"] == ["write"]
    assert rows[1]["expires_at"] == second["expires_at"]
    assert first["token"] not in out and second["token"] not in out


def test_rotate_through_cli(run, monkeypatch, capsys):
    assert run("tokens", "issue", "pavel", "--scope", "write", "--ttl", "300") == 0
    old = _out(capsys)
    monkeypatch.setenv("DEVTOOL_TOKEN", old["token"])
    before = time.time()
    assert run("tokens", "rotate") == 0
    after = time.time()
    new = _out(capsys)
    assert new["token"] != old["token"] and new["scopes"] == ["write"]
    assert before + 299 <= new["expires_at"] <= after + 301
    assert run("tokens", "check", "write") == 3
    capsys.readouterr()
    monkeypatch.setenv("DEVTOOL_TOKEN", new["token"])
    assert run("tokens", "check", "write") == 0
    assert _out(capsys)["id"] == new["id"]


def test_config_defaults(project):
    config = load_config(project / "devtool.toml")
    assert config.token_ttl == 3600
    assert config.tokens_path == project.resolve() / ".devtool" / "tokens.db"


def test_config_sets_token_lifetime_and_location(project, monkeypatch, capsys):
    monkeypatch.delenv("DEVTOOL_TOKEN", raising=False)
    with (project / "devtool.toml").open("a") as fh:
        fh.write('\n[tokens]\npath = "secrets/api.db"\nttl = 240\n')
    assert load_config(project / "devtool.toml").token_ttl == 240
    monkeypatch.chdir(project)
    before = time.time()
    assert main(["tokens", "issue", "zoe"]) == 0
    after = time.time()
    issued = _out(capsys)
    assert before + 239 <= issued["expires_at"] <= after + 241
    assert main(["tokens", "issue", "zoe", "--ttl", "45"]) == 0
    short = _out(capsys)
    assert before + 44 <= short["expires_at"] <= time.time() + 46
    stored = list_tokens(project / "secrets" / "api.db", "zoe")
    assert [i.token_id for i in stored] == [issued["id"], short["id"]]
    assert not (project / ".devtool" / "tokens.db").exists()


@pytest.mark.parametrize("ttl", ["0", "-10", "86401", '"long"'])
def test_invalid_token_ttl_in_config(project, ttl):
    with (project / "devtool.toml").open("a") as fh:
        fh.write(f"\n[tokens]\nttl = {ttl}\n")
    with pytest.raises(ConfigError):
        load_config(project / "devtool.toml")


def test_error_exit_codes(run, monkeypatch, capsys):
    assert run("tokens", "issue", "quinn", "--scope", "admin") == 1
    assert capsys.readouterr().err.startswith("devtool: error: ")
    assert run("tokens", "issue", "quinn", "--ttl", "0") == 1
    assert run("tokens", "issue", "quinn", "--ttl", "90000") == 1
    capsys.readouterr()
    assert run("tokens", "list", "quinn") == 0
    assert _out(capsys) == []
    assert run("tokens", "check", "read") == 1
    assert run("tokens", "revoke", "4242") == 1
    assert capsys.readouterr().err.splitlines()[-1] == "devtool: error: token 4242 is not active"
    monkeypatch.setenv("DEVTOOL_TOKEN", "tok_not-a-real-token")
    assert run("tokens", "check", "read") == 3
    assert run("tokens", "rotate") == 3
    assert capsys.readouterr().err == "devtool: error: token rejected\ndevtool: error: token rejected\n"
