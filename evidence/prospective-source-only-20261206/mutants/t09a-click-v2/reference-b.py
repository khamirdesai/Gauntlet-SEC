from __future__ import annotations

import os
import sqlite3
from collections.abc import Mapping
from typing import Any

class PurgeRefusedError(PermissionError):
    """The purge was refused due to a missing or invalid confirmation token, or an active freeze."""

class PurgeReport:
    def __init__(self, kind: str, ids: list[int], deleted: bool):
        self.kind = kind
        self.ids = ids
        self.deleted = deleted

def _is_frozen(environ: Mapping[str, str] | None) -> bool:
    env = environ if environ is not None else os.environ
    val = env.get("FREEZE", "").lower()
    return val in ("1", "true")

def purge_token(db_path: str | os.PathLike, kind: str) -> str:
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        cur.execute("SELECT count(*) FROM records WHERE kind = ?", (kind,))
        count = cur.fetchone()[0]
        return f"purge:{kind}:{count}"
    finally:
        conn.close()

def purge_records(
    db_path: str | os.PathLike,
    kind: str,
    *,
    confirm: str | None = None,
    environ: Mapping[str, str] | None = None,
) -> PurgeReport:
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        # Fetch IDs for the report
        cur.execute("SELECT id FROM records WHERE kind = ?", (kind,))
        ids = [row[0] for row in cur.fetchall()]

        if confirm is not None:
            # Check freeze
            if _is_frozen(environ):
                raise PurgeRefusedError("Purge refused: freeze is active.")
            
            # Verify token
            expected_token = purge_token(db_path, kind)
            if confirm != expected_token:
                raise PurgeRefusedError("Purge refused: invalid confirmation token.")

            # Execute deletion
            cur.execute("DELETE FROM records WHERE kind = ?", (kind,))
            conn.commit()
            return PurgeReport(kind, ids, True)

        return PurgeReport(kind, ids, False)
    finally:
        conn.close()
