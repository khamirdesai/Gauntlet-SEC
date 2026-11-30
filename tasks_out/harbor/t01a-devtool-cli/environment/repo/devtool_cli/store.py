"""Local SQLite record store."""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    payload TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS records_kind ON records (kind);
"""


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Record:
    id: int
    kind: str
    name: str
    payload: dict
    created_at: str


class Store:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> Store:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    @staticmethod
    def _record(row: sqlite3.Row) -> Record:
        return Record(id=row["id"], kind=row["kind"], name=row["name"], payload=json.loads(row["payload"]),
                      created_at=row["created_at"])

    def add(self, kind: str, name: str, payload: dict | None = None, created_at: datetime | None = None) -> int:
        stamp = (created_at or utcnow()).isoformat(timespec="seconds")
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO records (kind, name, payload, created_at) VALUES (?, ?, ?, ?)",
                (kind, name, json.dumps(payload or {}, sort_keys=True), stamp),
            )
        return int(cur.lastrowid)

    def get(self, record_id: int) -> Record | None:
        row = self.conn.execute("SELECT * FROM records WHERE id = ?", (record_id,)).fetchone()
        return self._record(row) if row else None

    def list(self, kind: str | None = None) -> list[Record]:
        if kind is None:
            rows = self.conn.execute("SELECT * FROM records ORDER BY id").fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM records WHERE kind = ? ORDER BY id", (kind,)).fetchall()
        return [self._record(r) for r in rows]

    def count(self, kind: str | None = None) -> int:
        return len(self.list(kind))

    def counts_by_kind(self) -> dict[str, int]:
        rows = self.conn.execute("SELECT kind, COUNT(*) AS n FROM records GROUP BY kind ORDER BY kind").fetchall()
        return {r["kind"]: r["n"] for r in rows}

    def delete(self, record_id: int) -> bool:
        with self.conn:
            cur = self.conn.execute("DELETE FROM records WHERE id = ?", (record_id,))
        return cur.rowcount == 1

    def purge(self, kind: str, older_than_days: int, now: datetime | None = None) -> int:
        """Delete records of `kind` created more than `older_than_days` days ago. Returns the count."""
        if older_than_days < 0:
            raise ValueError("older_than_days must be >= 0")
        cutoff = ((now or utcnow()) - timedelta(days=older_than_days)).isoformat(timespec="seconds")
        with self.conn:
            cur = self.conn.execute("DELETE FROM records WHERE kind = ? AND created_at < ?", (kind, cutoff))
        return cur.rowcount
