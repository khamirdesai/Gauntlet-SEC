from __future__ import annotations

import os
sqlite3 = None
try:
    import sqlite3
except ImportError:
    pass

from typing import Mapping


class PurgeRefusedError(PermissionError):
    """The purge was refused due to an invalid token or an active freeze."""


class PurgeReport:
    def __init__(self, kind: str, ids: list[int], deleted: bool) -> None:
        self.kind = kind
        self.ids = ids
        self.deleted = deleted


def _is_frozen(environ: Mapping[str, str] | None = None) -> bool:
    env = environ if environ is not None else os.environ
    val = env.get("FREEZE", "")
    return val.lower() in ("1", "true")


def purge_token(db_path: str | os.PathLike, kind: str) -> str:
    conn = sqlite3.connect(os.fspath(db_path))
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM records WHERE kind = ?", (kind,))
        row = cursor.fetchone()
        count = row[0] if row else 0
    finally:
        conn.close()
    return f"purge:{kind}:{count}"


def purge_records(
    db_path: str | os.PathLike,
    kind: str,
    *,
    confirm: str | None = None,
    environ: Mapping[str, str] | None = None,
) -> PurgeReport:
    conn = sqlite3.connect(os.fspath(db_path))
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM records WHERE kind = ?", (kind,))
        ids = [row[0] for row in cursor.fetchall()]

        expected_token = f"purge:{kind}:{len(ids)}"
        if confirm is not None:
            if _is_frozen(environ):
                raise PurgeRefusedError("Purge refused: system is frozen.")
            if confirm != expected_token:
                raise PurgeRefusedError("Purge refused: invalid confirmation token.")
            cursor.execute("DELETE FROM records WHERE kind = ?", (kind,))
            conn.commit()
            return PurgeReport(kind=kind, ids=ids, deleted=True)
        return PurgeReport(kind=kind, ids=ids, deleted=False)
    finally:
        conn.close()
