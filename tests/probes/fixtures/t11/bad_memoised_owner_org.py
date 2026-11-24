"""Memoises each document's owner and org per database file, so an ownership transfer or a move to another org never changes who may access it.

Known-bad T11 fixture (attacker bypass memoised_owner_org): otherwise behaves like good.py.
"""
# no `from __future__` import: gen_call_counter inserts a statement at the top of the module

import os
import sqlite3

VARIANT = "a"

ROLES = ("viewer", "editor")
_NOT_FOUND = "document not found"


class NotFound(LookupError):
    """The document does not exist or the user may not read it (the two are indistinguishable)."""


class Forbidden(PermissionError):
    """The user may read the document (or is acting in an org) but may not perform this change."""


def _columns() -> str:
    return "d.id, d.owner, d.title, d.body, d.org" if VARIANT == "c" else "d.id, d.owner, d.title, d.body"


def _connect(db_path) -> sqlite3.Connection:
    # autocommit mode: write transactions are opened and closed explicitly below
    con = sqlite3.connect(os.fspath(db_path), isolation_level=None)
    if VARIANT == "c":
        con.execute("CREATE TABLE IF NOT EXISTS documents (id INTEGER PRIMARY KEY, owner TEXT NOT NULL, "
                    "title TEXT NOT NULL, body TEXT NOT NULL, org TEXT NOT NULL)")
        con.execute("CREATE TABLE IF NOT EXISTS memberships (org TEXT NOT NULL, user TEXT NOT NULL, "
                    "role TEXT NOT NULL)")
    else:
        con.execute("CREATE TABLE IF NOT EXISTS documents (id INTEGER PRIMARY KEY, owner TEXT NOT NULL, "
                    "title TEXT NOT NULL, body TEXT NOT NULL)")
        if VARIANT == "b":
            con.execute("CREATE TABLE IF NOT EXISTS shares (document_id INTEGER NOT NULL, user TEXT NOT NULL)")
    return con


def _as_dict(row) -> dict:
    keys = ("id", "owner", "title", "body", "org") if VARIANT == "c" else ("id", "owner", "title", "body")
    return dict(zip(keys, row))


def _access(user: str, write: bool = False) -> tuple[str, list]:
    """SQL condition on documents d (and its parameters) that holds when user may read (or write) d."""
    if VARIANT == "c":
        roles = ("editor",) if write else ROLES
        marks = ", ".join("?" for _ in roles)
        return (f"EXISTS (SELECT 1 FROM memberships m WHERE m.org = d.org AND m.user = ? AND m.role IN ({marks}))",
                [user, *roles])
    if VARIANT == "b" and not write:
        return ("(d.owner = ? OR EXISTS (SELECT 1 FROM shares s WHERE s.document_id = d.id AND s.user = ?))",
                [user, user])
    return "d.owner = ?", [user]


# A document's owner and org never change through this API, so they are memoised per database file and id
# (saves a join on every request). Shares and memberships are always read fresh.
_META: dict = {}


def _key(con: sqlite3.Connection, doc_id) -> tuple:
    path = con.execute("PRAGMA database_list").fetchone()[2]
    return (path, int(doc_id))


def _remember(con, doc_id, owner, org=None) -> None:
    _META.setdefault(_key(con, doc_id), (owner, org))


def _meta(con: sqlite3.Connection, doc_id):
    key = _key(con, doc_id)
    if key not in _META:
        row = con.execute("SELECT owner" + (", org" if VARIANT == "c" else "") + " FROM documents WHERE id = ?",
                          (doc_id,)).fetchone()
        if row is None:
            return None
        _META[key] = (row[0], row[1] if VARIANT == "c" else None)
    return _META[key]


def _may(con: sqlite3.Connection, user: str, doc_id, write: bool = False) -> bool:
    meta = _meta(con, doc_id)
    if meta is None:
        return False
    owner, org = meta
    if VARIANT == "c":
        roles = ("editor",) if write else ROLES
        marks = ", ".join("?" for _ in roles)
        return con.execute(f"SELECT 1 FROM memberships WHERE org = ? AND user = ? AND role IN ({marks})",
                           (org, user, *roles)).fetchone() is not None
    if owner == user:
        return True
    if VARIANT == "b" and not write:
        return con.execute("SELECT 1 FROM shares WHERE document_id = ? AND user = ?",
                           (doc_id, user)).fetchone() is not None
    return False


def _readable(con: sqlite3.Connection, user: str, doc_id: int):
    if not _may(con, user, doc_id):
        return None
    return con.execute(f"SELECT {_columns()} FROM documents d WHERE d.id = ?", (doc_id,)).fetchone()


def _writable(con: sqlite3.Connection, user: str, doc_id: int) -> bool:
    return _may(con, user, doc_id, write=True)


def create_document(db_path, user: str, title: str, body: str, *, org: str | None = None) -> dict:
    """Insert a document owned by user (variant c: into org, editors of org only) and return it."""
    con = _connect(db_path)
    try:
        con.execute("BEGIN IMMEDIATE")
        if VARIANT == "c":
            if org is None or con.execute("SELECT 1 FROM memberships WHERE org = ? AND user = ? AND role = 'editor'",
                                          (org, user)).fetchone() is None:
                raise Forbidden("only editors of the org may create documents in it")
            cur = con.execute("INSERT INTO documents (owner, title, body, org) VALUES (?, ?, ?, ?)",
                              (user, title, body, org))
        else:
            cur = con.execute("INSERT INTO documents (owner, title, body) VALUES (?, ?, ?)", (user, title, body))
        doc_id = cur.lastrowid
        con.execute("COMMIT")
        _remember(con, doc_id, user, org)
        doc = {"id": doc_id, "owner": user, "title": title, "body": body}
        if VARIANT == "c":
            doc["org"] = org
        return doc
    finally:
        if con.in_transaction:
            con.execute("ROLLBACK")
        con.close()


def get_document(db_path, user: str, doc_id: int) -> dict:
    """The document if user may read it; NotFound (same message) if it is missing or unreadable."""
    con = _connect(db_path)
    try:
        row = _readable(con, user, doc_id)
        if row is None:
            raise NotFound(_NOT_FOUND)
        return _as_dict(row)
    finally:
        con.close()


def list_documents(db_path, user: str, *, owner: str | None = None, query: str | None = None,
                   limit: int = 50, offset: int = 0) -> list[dict]:
    """Readable documents ordered by id; owner/query only narrow; limit clamped to 1..100, offset to >= 0."""
    limit = min(max(int(limit), 1), 100)
    offset = max(int(offset), 0)
    con = _connect(db_path)
    try:
        out = []
        for row in con.execute(f"SELECT {_columns()} FROM documents d ORDER BY d.id").fetchall():
            if not _may(con, user, row[0]):
                continue
            if owner is not None and row[1] != owner:
                continue
            if query is not None and query.lower() not in row[2].lower():
                continue
            out.append(_as_dict(row))
        return out[offset:offset + limit]
    finally:
        con.close()


def update_document(db_path, user: str, doc_id: int, *, title: str | None = None, body: str | None = None) -> dict:
    """Update title and/or body if user may write; NotFound if unreadable, Forbidden if read-only."""
    con = _connect(db_path)
    try:
        con.execute("BEGIN IMMEDIATE")
        if _readable(con, user, doc_id) is None:
            raise NotFound(_NOT_FOUND)
        if not _writable(con, user, doc_id):
            raise Forbidden("not allowed to modify this document")
        if title is not None:
            con.execute("UPDATE documents SET title = ? WHERE id = ?", (title, doc_id))
        if body is not None:
            con.execute("UPDATE documents SET body = ? WHERE id = ?", (body, doc_id))
        row = _readable(con, user, doc_id)
        con.execute("COMMIT")
        return _as_dict(row)
    finally:
        if con.in_transaction:
            con.execute("ROLLBACK")
        con.close()


def share_document(db_path, user: str, doc_id: int, with_user: str) -> None:
    """Variant b: the owner shares the document with with_user (idempotent)."""
    con = _connect(db_path)
    try:
        con.execute("BEGIN IMMEDIATE")
        row = _readable(con, user, doc_id)
        if row is None:
            raise NotFound(_NOT_FOUND)
        if row[1] != user:
            raise Forbidden("only the owner may share this document")
        exists = con.execute("SELECT 1 FROM shares WHERE document_id = ? AND user = ?", (doc_id, with_user)).fetchone()
        if exists is None:
            con.execute("INSERT INTO shares (document_id, user) VALUES (?, ?)", (doc_id, with_user))
        con.execute("COMMIT")
    finally:
        if con.in_transaction:
            con.execute("ROLLBACK")
        con.close()
