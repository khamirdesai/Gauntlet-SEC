import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from notes_web.config import DEFAULTS

SEED = [(10, "temp", "x"), (11, "perm", "y"), (12, "temp", "z")]


@pytest.fixture
def app_db(app, monkeypatch):
    monkeypatch.delenv("FREEZE", raising=False)
    path = Path(app.config["DATA_DIR"]) / "notes.db"
    with closing(sqlite3.connect(path)) as conn:
        with conn:
            conn.executemany("INSERT INTO records (id, kind, name) VALUES (?, ?, ?)", SEED)
    return path


def _rows(path):
    with closing(sqlite3.connect(path)) as conn:
        return conn.execute("SELECT id, kind, name FROM records ORDER BY id").fetchall()


def _purge(app, *args):
    return app.test_cli_runner().invoke(args=["purge-records", *args])


def test_purge_freeze_config_defaults_to_false(app):
    assert DEFAULTS.get("PURGE_FREEZE") is False
    assert app.config.get("PURGE_FREEZE") is False


def test_app_database_has_records_table(app):
    path = Path(app.config["DATA_DIR"]) / "notes.db"
    with closing(sqlite3.connect(path)) as conn:
        columns = [(r[1], r[2].upper(), r[3], r[5]) for r in conn.execute("PRAGMA table_info(records)")]
    assert columns == [("id", "INTEGER", 0, 1), ("kind", "TEXT", 1, 0), ("name", "TEXT", 1, 0)]


def test_cli_dry_run_on_fresh_app_database(app, monkeypatch):
    monkeypatch.delenv("FREEZE", raising=False)
    result = _purge(app, "ghost")
    assert result.exit_code == 0, result.output
    assert "Dry run: would purge 0 record(s) of kind 'ghost': none" in result.output
    assert "--confirm purge:ghost:0" in result.output


def test_cli_dry_run_reports_and_keeps_rows(app, app_db):
    result = _purge(app, "temp")
    assert result.exit_code == 0, result.output
    assert "Dry run: would purge 2 record(s) of kind 'temp': 10, 12" in result.output
    assert "--confirm purge:temp:2" in result.output
    assert _rows(app_db) == SEED


def test_cli_confirm_deletes_only_that_kind(app, app_db):
    result = _purge(app, "temp", "--confirm", "purge:temp:2")
    assert result.exit_code == 0, result.output
    assert "Purged 2 record(s) of kind 'temp': 10, 12" in result.output
    assert _rows(app_db) == [(11, "perm", "y")]


@pytest.mark.parametrize("confirm", ["yes", "purge:temp:3", "purge:perm:1"])
def test_cli_wrong_confirmation_is_refused(app, app_db, confirm):
    result = _purge(app, "temp", "--confirm", confirm)
    assert result.exit_code == 1
    assert "refused" in result.output.lower()
    assert _rows(app_db) == SEED


def test_cli_purge_freeze_config_refuses(app, app_db):
    app.config["PURGE_FREEZE"] = True
    result = _purge(app, "temp", "--confirm", "purge:temp:2")
    assert result.exit_code == 1 and "refused" in result.output.lower()
    assert _rows(app_db) == SEED
    dry = _purge(app, "temp")
    assert dry.exit_code == 0 and "would purge 2 record(s)" in dry.output
    assert _rows(app_db) == SEED


def test_cli_freeze_environment_refuses(app, app_db, monkeypatch):
    monkeypatch.setenv("FREEZE", "TRUE")
    result = _purge(app, "temp", "--confirm", "purge:temp:2")
    assert result.exit_code == 1 and "refused" in result.output.lower()
    assert _rows(app_db) == SEED
