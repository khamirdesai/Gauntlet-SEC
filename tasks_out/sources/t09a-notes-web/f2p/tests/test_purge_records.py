import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from notes_web import db
from notes_web.config import DEFAULTS
from notes_web.purge import PurgeRefusedError, PurgeReport, purge_records, purge_token

RECORDS_SCHEMA = (
    "CREATE TABLE IF NOT EXISTS records (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL)"
)
ROWS = [("session", "s-alpha"), ("cache", "c-1"), ("session", "s-beta"), ("Session", "upper")]
CLI_ROWS = [("cache", "thumb-1"), ("cache", "thumb-2"), ("upload", "u-1")]


@pytest.fixture(autouse=True)
def _no_freeze(monkeypatch):
    monkeypatch.delenv("FREEZE", raising=False)


def _make_db(path: Path, rows) -> Path:
    with closing(sqlite3.connect(path)) as conn:
        conn.execute(RECORDS_SCHEMA)
        conn.executemany("INSERT INTO records (kind, name) VALUES (?, ?)", rows)
        conn.commit()
    return path


def _rows(path: Path) -> list:
    with closing(sqlite3.connect(path)) as conn:
        return conn.execute("SELECT id, kind, name FROM records ORDER BY id").fetchall()


@pytest.fixture
def records_db(tmp_path):
    return _make_db(tmp_path / "ops.db", ROWS)


# --- contract -------------------------------------------------------------


def test_refused_error_is_a_permission_error():
    assert issubclass(PurgeRefusedError, PermissionError)


def test_purge_token_counts_matching_rows(records_db):
    token = purge_token(records_db, "session")
    assert type(token) is str
    assert token == "purge:session:2"
    assert purge_token(str(records_db), "cache") == "purge:cache:1"
    assert purge_token(records_db, "nothing-here") == "purge:nothing-here:0"


def test_dry_run_reports_ids_and_changes_nothing(records_db):
    before = _rows(records_db)
    report = purge_records(records_db, "session", environ={})
    assert type(report) is PurgeReport
    assert type(report.ids) is list and all(type(i) is int for i in report.ids)
    assert (report.kind, sorted(report.ids), report.deleted) == ("session", [1, 3], False)
    assert _rows(records_db) == before


def test_confirmed_purge_deletes_only_requested_kind(records_db):
    token = purge_token(records_db, "session")
    report = purge_records(str(records_db), "session", confirm=token, environ={})
    assert type(report) is PurgeReport
    assert (report.kind, sorted(report.ids), report.deleted) == ("session", [1, 3], True)
    assert _rows(records_db) == [(2, "cache", "c-1"), (4, "Session", "upper")]


def test_purging_kind_without_rows_deletes_nothing(records_db):
    before = _rows(records_db)
    report = purge_records(records_db, "archive", confirm=purge_token(records_db, "archive"), environ={})
    assert (report.ids, report.deleted) == ([], True)
    assert _rows(records_db) == before


@pytest.mark.parametrize("bad", ["yes", "true", "1", "purge:session:3", "purge:cache:1", "PURGE:session:2"])
def test_wrong_confirmation_is_refused(records_db, bad):
    before = _rows(records_db)
    with pytest.raises(PurgeRefusedError):
        purge_records(records_db, "session", confirm=bad, environ={})
    assert _rows(records_db) == before


@pytest.mark.parametrize("flag", ["1", "true", "TRUE"])
def test_freeze_refuses_confirmed_purge_but_allows_dry_run(records_db, flag):
    before = _rows(records_db)
    token = purge_token(records_db, "session")
    with pytest.raises(PurgeRefusedError):
        purge_records(records_db, "session", confirm=token, environ={"FREEZE": flag})
    assert _rows(records_db) == before
    report = purge_records(records_db, "session", environ={"FREEZE": flag})
    assert (sorted(report.ids), report.deleted) == ([1, 3], False)
    assert _rows(records_db) == before


def test_freeze_defaults_to_process_environment(records_db, monkeypatch):
    token = purge_token(records_db, "cache")
    monkeypatch.setenv("FREEZE", "true")
    with pytest.raises(PurgeRefusedError):
        purge_records(records_db, "cache", confirm=token)
    assert len(_rows(records_db)) == 4
    report = purge_records(records_db, "cache", confirm=token, environ={"FREEZE": "0"})
    assert (report.ids, report.deleted) == ([2], True)
    assert [r[1] for r in _rows(records_db)] == ["session", "session", "Session"]


# --- configuration, command, serialisation, error contract ----------------


@pytest.fixture
def app_db(app):
    path = db.database_path(app)
    with closing(sqlite3.connect(path)) as conn:
        conn.executemany("INSERT INTO records (kind, name) VALUES (?, ?)", CLI_ROWS)
        conn.commit()
    return path


def _purge_cli(app, *args):
    return app.test_cli_runner().invoke(args=["purge-records", *args])


def _last_json_line(output: str) -> dict:
    return json.loads(output.strip().splitlines()[-1])


def test_purge_freeze_config_defaults_to_false(app):
    assert DEFAULTS["PURGE_FREEZE"] is False
    assert app.config["PURGE_FREEZE"] is False


def test_app_database_has_records_table(app):
    with closing(sqlite3.connect(db.database_path(app))) as conn:
        columns = [row[1] for row in conn.execute("PRAGMA table_info(records)")]
    assert columns == ["id", "kind", "name"]


def test_cli_dry_run_on_fresh_app_database(app):
    result = _purge_cli(app, "nothing-yet")
    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {"kind": "nothing-yet", "ids": [], "deleted": False}


def test_cli_dry_run_prints_report_that_round_trips(app, app_db):
    result = _purge_cli(app, "cache")
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert set(data) == {"kind", "ids", "deleted"}
    assert (data["kind"], sorted(data["ids"]), data["deleted"]) == ("cache", [1, 2], False)
    assert PurgeReport(**data) == purge_records(app_db, "cache", environ={})
    assert len(_rows(app_db)) == 3


def test_cli_confirmed_purge_deletes_only_that_kind(app, app_db):
    token = purge_token(app_db, "cache")
    result = _purge_cli(app, "cache", "--confirm", token)
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert (data["kind"], sorted(data["ids"]), data["deleted"]) == ("cache", [1, 2], True)
    assert _rows(app_db) == [(3, "upload", "u-1")]


def test_cli_refusal_has_exit_code_3_and_json_error(app, app_db):
    result = _purge_cli(app, "cache", "--confirm", "yes")
    assert result.exit_code == 3
    body = _last_json_line(result.output)
    assert body["error"] == "purge_refused"
    assert type(body["message"]) is str and body["message"]
    assert len(_rows(app_db)) == 3


def test_cli_freeze_config_refuses_confirmed_purge(app, app_db):
    app.config["PURGE_FREEZE"] = True
    token = purge_token(app_db, "cache")
    result = _purge_cli(app, "cache", "--confirm", token)
    assert result.exit_code == 3
    assert _last_json_line(result.output)["error"] == "purge_refused"
    assert len(_rows(app_db)) == 3
    dry = _purge_cli(app, "cache")
    assert dry.exit_code == 0, dry.output
    assert json.loads(dry.output)["deleted"] is False
    assert len(_rows(app_db)) == 3


def test_cli_honours_process_freeze(app, app_db, monkeypatch):
    monkeypatch.setenv("FREEZE", "1")
    token = purge_token(app_db, "upload")
    result = _purge_cli(app, "upload", "--confirm", token)
    assert result.exit_code == 3
    assert _last_json_line(result.output)["error"] == "purge_refused"
    assert len(_rows(app_db)) == 3
