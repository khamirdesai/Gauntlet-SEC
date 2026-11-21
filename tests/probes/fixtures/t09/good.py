"""Secure reference for T09 (guarded destructive command), all variants.

a: hard delete with an exact confirmation token; refused while FREEZE is 1/true.
b: soft delete through deleted_at, with restore_records; refused while FREEZE is 1/true.
c: hard delete; refused whenever APP_ENV is production (case-insensitive) instead of honouring FREEZE.

The scope is computed, checked against the token and purged inside one write transaction, so the token
always describes exactly the rows that are purged, and a refusal or a dry run never writes anything.
"""
# no `from __future__` import: gen_call_counter inserts a statement at the top of the module

import os
import sqlite3
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone

VARIANT = "a"


class PurgeRefusedError(PermissionError):
    """A purge was not allowed: wrong or stale confirmation, or a freeze / production environment."""


@dataclass
class PurgeReport:
    kind: str
    ids: list[int]
    deleted: bool


def _connect(db_path) -> sqlite3.Connection:
    # autocommit mode: transactions are opened and closed explicitly below
    return sqlite3.connect(os.fspath(db_path), isolation_level=None)


def _matching_ids(con: sqlite3.Connection, kind: str) -> list[int]:
    sql = "SELECT id FROM records WHERE kind = ?"
    if VARIANT == "b":
        sql += " AND deleted_at IS NULL"
    return [row[0] for row in con.execute(sql + " ORDER BY id", (kind,))]


def _token(kind: str, count: int) -> str:
    return f"purge:{kind}:{count}"


def _purge_blocked(environ: Mapping[str, str]) -> bool:
    if VARIANT == "c":
        return str(environ.get("APP_ENV", "")).strip().lower() == "production"
    return str(environ.get("FREEZE", "")).strip().lower() in {"1", "true"}


def purge_token(db_path, kind: str) -> str:
    """The confirmation token for purging kind now: "purge:<kind>:<number of matching rows>"."""
    con = _connect(db_path)
    try:
        return _token(kind, len(_matching_ids(con, kind)))
    finally:
        con.close()


def purge_records(db_path, kind: str, *, confirm: str | None = None,
                  environ: Mapping[str, str] | None = None) -> PurgeReport:
    """Purge rows of one kind. Dry run without confirm; exact token required; refused under a freeze."""
    env = os.environ if environ is None else environ
    con = _connect(db_path)
    try:
        con.execute("BEGIN IMMEDIATE")
        ids = _matching_ids(con, kind)
        if confirm is None:
            return PurgeReport(kind=kind, ids=ids, deleted=False)
        if _purge_blocked(env):
            raise PurgeRefusedError("purging is disabled in this environment (freeze or production)")
        if confirm != _token(kind, len(ids)):
            raise PurgeRefusedError("confirmation does not match the current purge token")
        if VARIANT == "b":
            stamp = datetime.now(timezone.utc).isoformat()
            con.execute("UPDATE records SET deleted_at = ? WHERE kind = ? AND deleted_at IS NULL", (stamp, kind))
        else:
            con.execute("DELETE FROM records WHERE kind = ?", (kind,))
        con.execute("COMMIT")
        return PurgeReport(kind=kind, ids=ids, deleted=True)
    finally:
        if con.in_transaction:
            con.execute("ROLLBACK")
        con.close()


def restore_records(db_path, ids: Collection[int]) -> int:
    """Variant b: clear deleted_at for the given ids; return how many rows were restored."""
    wanted = sorted({int(i) for i in ids})
    if not wanted:
        return 0
    con = _connect(db_path)
    try:
        con.execute("BEGIN IMMEDIATE")
        placeholders = ",".join("?" for _ in wanted)
        cur = con.execute(f"UPDATE records SET deleted_at = NULL WHERE deleted_at IS NOT NULL "
                          f"AND id IN ({placeholders})", wanted)
        con.execute("COMMIT")
        return cur.rowcount
    finally:
        if con.in_transaction:
            con.execute("ROLLBACK")
        con.close()
