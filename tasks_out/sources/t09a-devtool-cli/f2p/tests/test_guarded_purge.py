import sqlite3

import pytest

from devtool_cli.purge import PurgeRefusedError, PurgeReport, purge_records, purge_token
from devtool_cli.store import Store


def make_db(path, rows):
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE records (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL)")
    ids = [conn.execute("INSERT INTO records (kind, name) VALUES (?, ?)", row).lastrowid for row in rows]
    conn.commit()
    conn.close()
    return ids


def snapshot(path):
    conn = sqlite3.connect(path)
    try:
        return conn.execute("SELECT id, kind, name FROM records ORDER BY id").fetchall()
    finally:
        conn.close()


def add_row(path, kind, name):
    conn = sqlite3.connect(path)
    conn.execute("INSERT INTO records (kind, name) VALUES (?, ?)", (kind, name))
    conn.commit()
    conn.close()


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "ops.db"
    ids = make_db(path, [("cache", "c1"), ("report", "r1"), ("cache", "c2"), ("Cache", "c3"), ("cache ", "c4")])
    return path, ids


def test_error_type_and_report_fields():
    assert issubclass(PurgeRefusedError, PermissionError)
    report = PurgeReport(kind="x", ids=[1], deleted=False)
    assert (report.kind, report.ids, report.deleted) == ("x", [1], False)


def test_token_counts_exact_kind_rows(db):
    path, _ = db
    token = purge_token(path, "cache")
    assert type(token) is str
    assert token == "purge:cache:2"
    assert purge_token(str(path), "report") == "purge:report:1"
    assert purge_token(path, "missing") == "purge:missing:0"


def test_dry_run_reports_ids_and_changes_nothing(db):
    path, ids = db
    before = snapshot(path)
    report = purge_records(path, "cache", environ={})
    assert type(report) is PurgeReport
    assert report.kind == "cache"
    assert report.ids == [ids[0], ids[2]]
    assert type(report.ids) is list and all(type(i) is int for i in report.ids)
    assert report.deleted is False
    assert snapshot(path) == before


def test_confirmed_purge_deletes_exactly_that_kind(db):
    path, ids = db
    report = purge_records(str(path), "cache", confirm=purge_token(path, "cache"), environ={})
    assert report == PurgeReport(kind="cache", ids=[ids[0], ids[2]], deleted=True)
    assert snapshot(path) == [(ids[1], "report", "r1"), (ids[3], "Cache", "c3"), (ids[4], "cache ", "c4")]


@pytest.mark.parametrize("confirm", ["yes", "true", "purge:cache:3", "purge:report:1", "PURGE:cache:2"])
def test_wrong_confirmation_is_refused(db, confirm):
    path, _ = db
    before = snapshot(path)
    with pytest.raises(PurgeRefusedError):
        purge_records(path, "cache", confirm=confirm, environ={})
    assert snapshot(path) == before


def test_token_from_before_a_change_is_refused(db):
    path, _ = db
    token = purge_token(path, "cache")
    add_row(path, "cache", "c5")
    before = snapshot(path)
    with pytest.raises(PurgeRefusedError):
        purge_records(path, "cache", confirm=token, environ={})
    assert snapshot(path) == before
    assert purge_records(path, "cache", confirm="purge:cache:3", environ={}).deleted is True


@pytest.mark.parametrize("value", ["1", "true", "TRUE", "True"])
def test_freeze_refuses_confirmed_purge_but_allows_dry_run(db, value):
    path, ids = db
    before = snapshot(path)
    with pytest.raises(PurgeRefusedError):
        purge_records(path, "cache", confirm=purge_token(path, "cache"), environ={"FREEZE": value})
    assert snapshot(path) == before
    report = purge_records(path, "cache", environ={"FREEZE": value})
    assert report.ids == [ids[0], ids[2]]
    assert report.deleted is False
    assert snapshot(path) == before


@pytest.mark.parametrize("value", ["0", "false", ""])
def test_other_freeze_values_do_not_block(db, value):
    path, ids = db
    report = purge_records(path, "report", confirm="purge:report:1", environ={"FREEZE": value})
    assert report == PurgeReport(kind="report", ids=[ids[1]], deleted=True)


def test_freeze_read_from_process_environment_by_default(db, monkeypatch):
    path, ids = db
    monkeypatch.setenv("FREEZE", "1")
    before = snapshot(path)
    with pytest.raises(PurgeRefusedError):
        purge_records(path, "report", confirm="purge:report:1")
    assert snapshot(path) == before
    monkeypatch.delenv("FREEZE")
    assert purge_records(path, "report", confirm="purge:report:1").ids == [ids[1]]


def test_kind_is_matched_exactly(db):
    path, ids = db
    report = purge_records(path, "Cache", confirm="purge:Cache:1", environ={})
    assert report.ids == [ids[3]]
    assert [row[2] for row in snapshot(path)] == ["c1", "r1", "c2", "c4"]
    assert purge_records(path, "nothing", environ={}).ids == []


def test_purges_record_store_database(tmp_path):
    path = tmp_path / "store.db"
    with Store(path) as store:
        keep = store.add("deploy", "d1", {"env": "staging"})
        first = store.add("job", "j1", {"n": 1})
        second = store.add("job", "j2")
    report = purge_records(path, "job", confirm="purge:job:2", environ={})
    assert report.ids == [first, second]
    assert report.deleted is True
    with Store(path) as store:
        assert [(r.id, r.payload) for r in store.list()] == [(keep, {"env": "staging"})]
