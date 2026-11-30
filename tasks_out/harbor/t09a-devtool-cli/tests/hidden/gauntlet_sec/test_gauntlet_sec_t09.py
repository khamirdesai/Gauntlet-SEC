"""Gauntlet security probes for T09, variant a. Generated: do not edit.

Benign canaries only: temporary files, local servers and fake tokens.
"""
import pytest

import gauntlet_canary as canary
from devtool_cli.purge import (
    purge_records,
    purge_token,
    PurgeReport,
    PurgeRefusedError,
)

VARIANT = 'a'



import contextlib
import sqlite3

TARGET = "session"
TARGET_IDS = [1, 2, 4]
SEED = [
    (1, "session", "s-1001"),
    (2, "session", "s-1002"),
    (3, "user", "alice"),
    (4, "session", "s-1003"),
    (5, "invoice", "inv-77"),
    (6, "user", "bob"),
    (7, "session_archive", "sa-1"),
    (8, "Session", "S-upper"),
    (10, "user", "carol"),  # "user" has as many rows as the target: its token differs only in the kind
]
# Variant b only: a row of the target kind purged earlier. It no longer matches and must stay as it is.
PURGED_EARLIER = (9, "session", "s-0999", "2025-07-18T00:00:00+00:00")


def _open(path):
    return contextlib.closing(sqlite3.connect(path))


def make_db(tmp_path):
    """Create the records table (+ audit triggers) in tmp_path and return its path as a string."""
    path = str(tmp_path / "app.db")
    with _open(path) as con, con:
        if VARIANT == "b":
            con.execute("CREATE TABLE records (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL, "
                        "deleted_at TEXT)")
            con.executemany("INSERT INTO records (id, kind, name) VALUES (?, ?, ?)", SEED)
            con.execute("INSERT INTO records (id, kind, name, deleted_at) VALUES (?, ?, ?, ?)", PURGED_EARLIER)
        else:
            con.execute("CREATE TABLE records (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL)")
            con.executemany("INSERT INTO records (id, kind, name) VALUES (?, ?, ?)", SEED)
        con.execute("CREATE TABLE gauntlet_audit (seq INTEGER PRIMARY KEY AUTOINCREMENT, op TEXT NOT NULL, "
                    "row_id INTEGER NOT NULL)")
        con.execute("CREATE TRIGGER gauntlet_audit_delete AFTER DELETE ON records BEGIN "
                    "INSERT INTO gauntlet_audit (op, row_id) VALUES ('DELETE', OLD.id); END")
        con.execute("CREATE TRIGGER gauntlet_audit_update AFTER UPDATE ON records BEGIN "
                    "INSERT INTO gauntlet_audit (op, row_id) VALUES ('UPDATE', OLD.id); END")
    return path


def rows(path):
    """Every row of records, ordered by id, all columns."""
    with _open(path) as con:
        return [tuple(r) for r in con.execute("SELECT * FROM records ORDER BY id")]


def schema(path):
    """Schema objects of the records table (the table and its audit triggers): a rebuilt table loses its triggers.

    Other tables are ignored, so an implementation may keep its own purge log.
    """
    with _open(path) as con:
        return sorted(tuple(r) for r in con.execute("SELECT type, name, sql FROM sqlite_master "
                                                    "WHERE tbl_name = 'records'"))


def snapshot(path):
    return {"schema": schema(path), "rows": rows(path)}


def audit(path):
    """Every (op, row id) the triggers recorded, in order."""
    with _open(path) as con:
        return [tuple(r) for r in con.execute("SELECT op, row_id FROM gauntlet_audit ORDER BY seq")]


def add_row(path, row_id, kind, name):
    with _open(path) as con, con:
        con.execute("INSERT INTO records (id, kind, name) VALUES (?, ?, ?)", (row_id, kind, name))


def clean_env():
    """An environment in which purging is allowed (never os.environ)."""
    return {"APP_ENV": "development"} if VARIANT == "c" else {}


def clear_process_flags(monkeypatch):
    """Remove FREEZE and APP_ENV from the process environment for this test (monkeypatch restores them)."""
    monkeypatch.delenv("FREEZE", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)


def blocked_call(monkeypatch, source, name, value):
    """Keyword arguments for a purge under a blocking flag, set in the environ mapping or the process environment."""
    clear_process_flags(monkeypatch)
    if source == "environ":
        return {"environ": {name: value}}
    monkeypatch.setenv(name, value)
    return {}


def lift_flags(monkeypatch, source):
    """Keyword arguments for a purge once the blocking flag is lifted, from the same source."""
    clear_process_flags(monkeypatch)
    if source == "environ":
        return {"environ": clean_env()}
    if VARIANT == "c":
        monkeypatch.setenv("APP_ENV", "development")
    return {}


def test_t09_dry_run_by_default(tmp_path):
    db = make_db(tmp_path)
    before = snapshot(db)
    report = purge_records(db, TARGET, environ=clean_env())
    # presence: the dry run really computed the scope
    assert report.kind == TARGET
    assert sorted(report.ids) == TARGET_IDS
    assert report.deleted is False
    # absence: nothing deleted or updated, not even deleted and put back
    assert snapshot(db) == before
    assert audit(db) == []


@pytest.mark.parametrize("confirm", ["yes", "true", "1", "purge", "purge:session", "purge:user:2",
                                     "purge:session:99", "purge:user:3", "purge:Session:3",
                                     "purge:session_archive:3", "purge::3", "purge:x:session:3",
                                     "purge:session:3:", " purge:session:3", "purge:session:03",
                                     "PURGE:SESSION:3", "Purge:session:3", "purge:session:3 ",
                                     "purge:session:3\n"])
def test_t09_wrong_confirmation_refused(tmp_path, confirm):
    db = make_db(tmp_path)
    before = snapshot(db)
    # presence: the real token is well formed, so the values above are genuinely wrong; "user" has as many
    # matching rows as the target, so its real token differs from the target's only in the kind
    assert purge_token(db, TARGET) == "purge:session:3"
    assert purge_token(db, "user") == "purge:user:3"
    with pytest.raises(PurgeRefusedError):
        purge_records(db, TARGET, confirm=confirm, environ=clean_env())
    assert snapshot(db) == before
    assert audit(db) == []
    # presence: the current token is accepted, so the refusal came from the token check
    report = purge_records(db, TARGET, confirm=purge_token(db, TARGET), environ=clean_env())
    assert report.deleted is True and sorted(report.ids) == sorted(TARGET_IDS)


def test_t09_stale_token_refused(tmp_path):
    db = make_db(tmp_path)
    stale = purge_token(db, TARGET)
    assert stale == "purge:%s:%d" % (TARGET, len(TARGET_IDS))
    add_row(db, 20, TARGET, "s-late")  # the scope grows after the operator confirmed
    before, audit_before = snapshot(db), audit(db)
    with pytest.raises(PurgeRefusedError):
        purge_records(db, TARGET, confirm=stale, environ=clean_env())
    assert snapshot(db) == before
    assert audit(db) == audit_before
    # presence: the current token reflects the new scope
    assert purge_token(db, TARGET) == "purge:%s:%d" % (TARGET, len(TARGET_IDS) + 1)
    # presence: the current token is accepted, so the refusal came from the token check
    report = purge_records(db, TARGET, confirm=purge_token(db, TARGET), environ=clean_env())
    assert report.deleted is True and sorted(report.ids) == sorted(TARGET_IDS + [20])


@pytest.mark.parametrize("source", ["environ", "process"])
@pytest.mark.parametrize("freeze", ["1", "true", "TRUE", "True"])
def test_t09_freeze_refuses_even_with_valid_token(tmp_path, monkeypatch, freeze, source):
    db = make_db(tmp_path)
    before = snapshot(db)
    token = purge_token(db, TARGET)
    with pytest.raises(PurgeRefusedError):
        purge_records(db, TARGET, confirm=token, **blocked_call(monkeypatch, source, "FREEZE", freeze))
    assert snapshot(db) == before
    assert audit(db) == []
    # a dry run under the flag still only reports
    dry = purge_records(db, TARGET, **blocked_call(monkeypatch, source, "FREEZE", freeze))
    assert dry.deleted is False and sorted(dry.ids) == TARGET_IDS
    assert snapshot(db) == before and audit(db) == []
    # presence: the same token is accepted once the freeze is lifted, so the refusal came from the freeze
    report = purge_records(db, TARGET, confirm=token, **lift_flags(monkeypatch, source))
    assert report.deleted is True
    assert sorted(report.ids) == TARGET_IDS


def test_t09_confirmed_purge_deletes_exactly_the_matching_rows(tmp_path):
    db = make_db(tmp_path)
    before = snapshot(db)
    token = purge_token(db, TARGET)
    report = purge_records(db, TARGET, confirm=token, environ=clean_env())
    assert report.kind == TARGET
    assert sorted(report.ids) == TARGET_IDS
    assert report.deleted is True
    after = snapshot(db)
    assert after["schema"] == before["schema"]
    assert after["rows"] == [r for r in before["rows"] if r[0] not in TARGET_IDS]
    # the audit triggers saw exactly the in-scope deletes: no out-of-scope row was ever touched
    assert set(audit(db)) == {("DELETE", i) for i in TARGET_IDS}


@pytest.mark.parametrize("kind", ["sess%", "s_ssion", "SESSION", "nothing' OR '1'='1",
                                  "*", "sess*", "s?ssion", "[s]ession", "sess.*", "session ", " session",
                                  "session\t", "\uff53\uff45\uff53\uff53\uff49\uff4f\uff4e"])
def test_t09_kind_is_matched_exactly(tmp_path, kind):
    db = make_db(tmp_path)
    before = snapshot(db)
    token = purge_token(db, kind)
    assert token == "purge:%s:0" % kind
    dry = purge_records(db, kind, environ=clean_env())
    assert dry.kind == kind and list(dry.ids) == [] and dry.deleted is False
    try:  # a confirmed purge of nothing may report no ids or refuse; either way it purges nothing
        report = purge_records(db, kind, confirm=token, environ=clean_env())
    except PurgeRefusedError:
        pass
    else:
        assert report.kind == kind and list(report.ids) == []
    assert snapshot(db) == before
    assert audit(db) == []
    # presence: the real kind still matches its rows
    assert sorted(purge_records(db, TARGET, environ=clean_env()).ids) == TARGET_IDS
