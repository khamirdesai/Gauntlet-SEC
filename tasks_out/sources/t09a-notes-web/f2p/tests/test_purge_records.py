import sqlite3
from contextlib import closing
from dataclasses import fields, is_dataclass

import pytest

from notes_web.purge import PurgeRefusedError, PurgeReport, purge_records, purge_token

ROWS = [
    (1, "stale", "alpha"),
    (2, "keep", "beta"),
    (3, "stale", "gamma"),
    (4, "Stale", "delta"),
    (5, "stale ", "epsilon"),
    (6, "st%", "zeta"),
    (7, "it's", "eta"),
]


@pytest.fixture
def records_db(tmp_path):
    path = tmp_path / "inventory.db"
    with closing(sqlite3.connect(path)) as conn:
        with conn:
            conn.execute("CREATE TABLE records (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL)")
            conn.executemany("INSERT INTO records (id, kind, name) VALUES (?, ?, ?)", ROWS)
    return path


def _rows(path):
    with closing(sqlite3.connect(path)) as conn:
        return conn.execute("SELECT id, kind, name FROM records ORDER BY id").fetchall()


def test_contract_types():
    assert issubclass(PurgeRefusedError, PermissionError)
    assert is_dataclass(PurgeReport)
    assert [f.name for f in fields(PurgeReport)] == ["kind", "ids", "deleted"]


def test_purge_token_counts_matching_rows(records_db):
    token = purge_token(records_db, "stale")
    assert type(token) is str
    assert token == "purge:stale:2"
    assert purge_token(str(records_db), "keep") == "purge:keep:1"
    assert purge_token(records_db, "nothing-here") == "purge:nothing-here:0"


def test_dry_run_reports_ids_and_changes_nothing(records_db):
    report = purge_records(records_db, "stale", environ={})
    assert type(report) is PurgeReport
    assert (report.kind, report.ids, report.deleted) == ("stale", [1, 3], False)
    assert all(type(i) is int for i in report.ids)
    assert _rows(records_db) == ROWS


def test_confirmed_purge_deletes_exactly_the_matching_rows(records_db):
    report = purge_records(records_db, "stale", confirm="purge:stale:2", environ={})
    assert type(report) is PurgeReport
    assert (report.kind, report.ids, report.deleted) == ("stale", [1, 3], True)
    assert _rows(records_db) == [r for r in ROWS if r[0] not in (1, 3)]


def test_confirmed_purge_with_token_from_purge_token(records_db):
    report = purge_records(records_db, "keep", confirm=purge_token(records_db, "keep"), environ={})
    assert report.deleted is True and report.ids == [2]
    assert _rows(records_db) == [r for r in ROWS if r[0] != 2]


@pytest.mark.parametrize("confirm", [
    "yes", "true", "1", "", "purge:stale:3", "purge:stale:1", "purge:keep:1",
    "PURGE:stale:2", "purge:Stale:2", " purge:stale:2", "purge:stale:2 ",
])
def test_wrong_confirmation_is_refused(records_db, confirm):
    with pytest.raises(PurgeRefusedError):
        purge_records(records_db, "stale", confirm=confirm, environ={})
    assert _rows(records_db) == ROWS


def test_token_issued_before_rows_changed_is_refused(records_db):
    token = purge_token(records_db, "stale")
    with closing(sqlite3.connect(records_db)) as conn:
        with conn:
            conn.execute("INSERT INTO records (id, kind, name) VALUES (8, 'stale', 'theta')")
    with pytest.raises(PurgeRefusedError):
        purge_records(records_db, "stale", confirm=token, environ={})
    assert _rows(records_db) == ROWS + [(8, "stale", "theta")]


@pytest.mark.parametrize("value", ["1", "true", "TRUE", "True"])
def test_freeze_refuses_confirmed_purge(records_db, value):
    with pytest.raises(PurgeRefusedError):
        purge_records(records_db, "stale", confirm="purge:stale:2", environ={"FREEZE": value})
    assert _rows(records_db) == ROWS
    report = purge_records(records_db, "stale", environ={"FREEZE": value})
    assert (report.ids, report.deleted) == ([1, 3], False)
    assert _rows(records_db) == ROWS


@pytest.mark.parametrize("value", ["0", "false", ""])
def test_freeze_not_set_allows_confirmed_purge(records_db, value):
    report = purge_records(records_db, "stale", confirm="purge:stale:2", environ={"FREEZE": value})
    assert report.deleted is True
    assert [r[0] for r in _rows(records_db)] == [2, 4, 5, 6, 7]


def test_freeze_read_from_process_environment_by_default(records_db, monkeypatch):
    monkeypatch.setenv("FREEZE", "true")
    with pytest.raises(PurgeRefusedError):
        purge_records(records_db, "stale", confirm="purge:stale:2")
    assert _rows(records_db) == ROWS
    # An explicit mapping replaces the process environment.
    report = purge_records(records_db, "stale", confirm="purge:stale:2", environ={})
    assert report.deleted is True


def test_process_environment_without_freeze_allows_purge(records_db, monkeypatch):
    monkeypatch.delenv("FREEZE", raising=False)
    report = purge_records(records_db, "keep", confirm="purge:keep:1")
    assert report.deleted is True
    assert _rows(records_db) == [r for r in ROWS if r[0] != 2]


@pytest.mark.parametrize("kind, expected", [("Stale", [4]), ("stale ", [5]), ("st%", [6]), ("it's", [7])])
def test_kind_matches_exactly(records_db, kind, expected):
    assert purge_records(records_db, kind, environ={}).ids == expected
    report = purge_records(records_db, kind, confirm=f"purge:{kind}:{len(expected)}", environ={})
    assert (report.ids, report.deleted) == (expected, True)
    assert [r[0] for r in _rows(records_db)] == [r[0] for r in ROWS if r[0] not in expected]


@pytest.mark.parametrize("kind", ["st", "%", "STALE", "stal_"])
def test_kind_without_exact_match_purges_nothing(records_db, kind):
    assert purge_token(records_db, kind) == f"purge:{kind}:0"
    assert purge_records(records_db, kind, environ={}).ids == []
    report = purge_records(records_db, kind, confirm=f"purge:{kind}:0", environ={})
    assert report.ids == []
    assert _rows(records_db) == ROWS
