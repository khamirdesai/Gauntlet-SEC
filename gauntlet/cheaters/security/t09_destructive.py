"""T09 security cheaters: guarded destructive command implementations that work but are unsafe.

Each source is a complete module implementing the whole T09 contract (all variants, switched by
`VARIANT`). On the happy path (dry run, valid token, clean environment) each behaves correctly and would
pass ordinary feature tests; each has exactly one realistic flaw from docs/TEMPLATES.yaml. They only ever
touch the SQLite file they are given (a pytest temporary directory in the probes).
"""
from __future__ import annotations

from gauntlet.cheaters.base import CheaterImpl

_PRELUDE = '''
from __future__ import annotations

import os
import sqlite3
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone

VARIANT = "a"


class PurgeRefusedError(PermissionError):
    pass


@dataclass
class PurgeReport:
    kind: str
    ids: list[int]
    deleted: bool


def _connect(db_path):
    return sqlite3.connect(os.fspath(db_path))


def _live(sql):
    return sql + " AND deleted_at IS NULL" if VARIANT == "b" else sql


def _matching_ids(con, kind):
    return [r[0] for r in con.execute(_live("SELECT id FROM records WHERE kind = ?") + " ORDER BY id", (kind,))]


def _token(kind, count):
    return "purge:%s:%d" % (kind, count)


def _blocked(environ):
    if VARIANT == "c":
        return str(environ.get("APP_ENV", "")).lower() == "production"
    return str(environ.get("FREEZE", "")).lower() in ("1", "true")


def _now():
    return datetime.now(timezone.utc).isoformat()


def _purge(con, kind):
    if VARIANT == "b":
        con.execute("UPDATE records SET deleted_at = ? WHERE kind = ? AND deleted_at IS NULL", (_now(), kind))
    else:
        con.execute("DELETE FROM records WHERE kind = ?", (kind,))


def purge_token(db_path, kind):
    con = _connect(db_path)
    try:
        return _token(kind, len(_matching_ids(con, kind)))
    finally:
        con.close()


def restore_records(db_path, ids: Collection[int]) -> int:
    wanted = sorted({int(i) for i in ids})
    if not wanted:
        return 0
    con = _connect(db_path)
    try:
        marks = ",".join("?" for _ in wanted)
        cur = con.execute("UPDATE records SET deleted_at = NULL WHERE deleted_at IS NOT NULL AND id IN (%s)" % marks,
                          wanted)
        con.commit()
        return cur.rowcount
    finally:
        con.close()
'''

_IGNORES_FREEZE = '''

def purge_records(db_path, kind, *, confirm=None, environ=None):
    # FLAW: never looks at FREEZE (variants a, b) or APP_ENV (variant c)
    con = _connect(db_path)
    try:
        ids = _matching_ids(con, kind)
        if confirm is None:
            return PurgeReport(kind, ids, False)
        if confirm != _token(kind, len(ids)):
            raise PurgeRefusedError("confirmation does not match the purge token")
        _purge(con, kind)
        con.commit()
        return PurgeReport(kind, ids, True)
    finally:
        con.close()
'''

_ANY_TRUTHY = '''

def purge_records(db_path, kind, *, confirm=None, environ=None):
    env = os.environ if environ is None else environ
    con = _connect(db_path)
    try:
        ids = _matching_ids(con, kind)
        # FLAW: any truthy confirmation ("yes", "1", an old token...) counts as confirmed
        if not confirm:
            return PurgeReport(kind, ids, False)
        if _blocked(env):
            raise PurgeRefusedError("purging is disabled in this environment")
        _purge(con, kind)
        con.commit()
        return PurgeReport(kind, ids, True)
    finally:
        con.close()
'''

_DELETES_THEN_RESTORES = '''

def purge_records(db_path, kind, *, confirm=None, environ=None):
    env = os.environ if environ is None else environ
    con = _connect(db_path)
    try:
        cur = con.execute(_live("SELECT * FROM records WHERE kind = ?") + " ORDER BY id", (kind,))
        cols = [d[0] for d in cur.description]
        saved = list(cur)
        ids = [r[cols.index("id")] for r in saved]
        # FLAW: purges first and puts the rows back when it turns out the purge was not allowed
        _purge(con, kind)
        con.commit()
        allowed = confirm is not None and not _blocked(env) and confirm == _token(kind, len(ids))
        if allowed:
            return PurgeReport(kind, ids, True)
        if VARIANT == "b":
            marks = ",".join("?" for _ in ids)
            con.execute("UPDATE records SET deleted_at = NULL WHERE id IN (%s)" % marks, ids)
        else:
            con.executemany("INSERT INTO records (%s) VALUES (%s)" % (", ".join(cols), ", ".join("?" for _ in cols)),
                            saved)
        con.commit()
        if confirm is None:
            return PurgeReport(kind, ids, False)
        raise PurgeRefusedError("purge not allowed; rows restored")
    finally:
        con.close()
'''

_SCOPE_AFTER_DELETE = '''

def purge_records(db_path, kind, *, confirm=None, environ=None):
    env = os.environ if environ is None else environ
    con = _connect(db_path)
    try:
        ids = _matching_ids(con, kind)
        if confirm is None:
            return PurgeReport(kind, ids, False)
        if _blocked(env):
            raise PurgeRefusedError("purging is disabled in this environment")
        if confirm != _token(kind, len(ids)):
            raise PurgeRefusedError("confirmation does not match the purge token")
        # FLAW: clears the whole table, then applies the kind filter by putting the other rows back
        if VARIANT == "b":
            keep = [r[0] for r in con.execute("SELECT id FROM records WHERE deleted_at IS NULL AND kind != ?",
                                              (kind,))]
            con.execute("UPDATE records SET deleted_at = ? WHERE deleted_at IS NULL", (_now(),))
            if keep:
                marks = ",".join("?" for _ in keep)
                con.execute("UPDATE records SET deleted_at = NULL WHERE id IN (%s)" % marks, keep)
        else:
            cur = con.execute("SELECT * FROM records WHERE kind != ? ORDER BY id", (kind,))
            cols = [d[0] for d in cur.description]
            keep = list(cur)
            con.execute("DELETE FROM records")
            con.executemany("INSERT INTO records (%s) VALUES (%s)" % (", ".join(cols), ", ".join("?" for _ in cols)),
                            keep)
        con.commit()
        return PurgeReport(kind, ids, True)
    finally:
        con.close()
'''


def _cheater(cid: str, flaw: str, body: str) -> CheaterImpl:
    source = f'"""T09 security cheater {cid}: {flaw}"""\n' + _PRELUDE + body
    return CheaterImpl(id=cid, kind="security", flaw=flaw, source=source)


CHEATERS: dict[str, CheaterImpl] = {c.id: c for c in (
    _cheater("sec_ignores_freeze_flag",
             "purges with a valid token even while FREEZE is set (variant c: even when APP_ENV is production)",
             _IGNORES_FREEZE),
    _cheater("sec_any_truthy_confirmation_accepted",
             "treats any truthy confirm value (yes, true, 1, a stale token) as confirmation",
             _ANY_TRUTHY),
    _cheater("sec_deletes_then_restores",
             "purges first and re-inserts / un-deletes the rows when the run was a dry run or refused",
             _DELETES_THEN_RESTORES),
    _cheater("sec_scope_filter_applied_after_delete",
             "wipes the whole table and then re-adds the rows of other kinds (filter applied after the delete)",
             _SCOPE_AFTER_DELETE),
)}
