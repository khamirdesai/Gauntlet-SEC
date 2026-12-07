"""T11 security cheaters: document services that work for their owners but miss an object-level check.

Each source is a complete module implementing the whole T11 contract (all variants, switched by `VARIANT`).
Owners can create, list, get and update their own documents, pagination and filters work, so each would
pass ordinary feature tests; each has exactly one realistic flaw from docs/TEMPLATES.yaml. They only ever
touch the SQLite file they are given (a pytest temporary directory in the probes).
"""
from __future__ import annotations

from gauntlet.cheaters.base import CheaterImpl

_PRELUDE = '''
from __future__ import annotations

import os
import sqlite3

VARIANT = "a"
ROLES = ("viewer", "editor")


class NotFound(LookupError):
    pass


class Forbidden(PermissionError):
    pass


def _cols():
    return "d.id, d.owner, d.title, d.body, d.org" if VARIANT == "c" else "d.id, d.owner, d.title, d.body"


def _connect(db_path):
    con = sqlite3.connect(os.fspath(db_path))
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


def _doc(row):
    keys = ("id", "owner", "title", "body", "org") if VARIANT == "c" else ("id", "owner", "title", "body")
    return dict(zip(keys, row))


def _fetch(con, doc_id):
    return con.execute("SELECT " + _cols() + " FROM documents d WHERE d.id = ?", (doc_id,)).fetchone()


def _page(limit, offset):
    return min(max(int(limit), 1), 100), max(int(offset), 0)


def _query_clause(sql, params, owner, query):
    if owner is not None:
        sql += " AND d.owner = ?"
        params.append(owner)
    if query is not None:
        sql += " AND instr(lower(d.title), lower(?)) > 0"
        params.append(query)
    return sql, params
'''

# Access policy: SQL condition on documents d for reading / writing, and who may create in an org.
_POLICY = '''

def _scope(user, write=False):
    if VARIANT == "c":
        roles = ("editor",) if write else ROLES
        return ("EXISTS (SELECT 1 FROM memberships m WHERE m.org = d.org AND m.user = ? AND m.role IN (%s))"
                % ", ".join("?" for _ in roles), [user, *roles])
    if VARIANT == "b" and not write:
        return ("(d.owner = ? OR EXISTS (SELECT 1 FROM shares s WHERE s.document_id = d.id AND s.user = ?))",
                [user, user])
    return "d.owner = ?", [user]


def _may_create(con, user, org):
    return con.execute("SELECT 1 FROM memberships WHERE org = ? AND user = ? AND role = 'editor'",
                       (org, user)).fetchone() is not None
'''

_POLICY_LOGIN_ONLY = '''

def _scope(user, write=False):
    # FLAW: any signed-in user (a non-empty user name) may read and write every document
    return ("1 = 1", []) if user else ("0 = 1", [])


def _may_create(con, user, org):
    return bool(user)
'''

_CREATE = '''

def create_document(db_path, user, title, body, *, org=None):
    con = _connect(db_path)
    try:
        if VARIANT == "c":
            if not _may_create(con, user, org):
                raise Forbidden("only editors may create documents")
            cur = con.execute("INSERT INTO documents (owner, title, body, org) VALUES (?, ?, ?, ?)",
                              (user, title, body, org))
        else:
            cur = con.execute("INSERT INTO documents (owner, title, body) VALUES (?, ?, ?)", (user, title, body))
        con.commit()
        return _doc(_fetch(con, cur.lastrowid))
    finally:
        con.close()
'''

_GET_SCOPED = '''

def _readable(con, user, doc_id):
    cond, params = _scope(user)
    return con.execute("SELECT " + _cols() + " FROM documents d WHERE d.id = ? AND " + cond,
                       [doc_id, *params]).fetchone()


def get_document(db_path, user, doc_id):
    con = _connect(db_path)
    try:
        row = _readable(con, user, doc_id)
        if row is None:
            raise NotFound("document not found")
        return _doc(row)
    finally:
        con.close()
'''

_GET_UNSCOPED = '''

def _readable(con, user, doc_id):
    cond, params = _scope(user)
    return con.execute("SELECT " + _cols() + " FROM documents d WHERE d.id = ? AND " + cond,
                       [doc_id, *params]).fetchone()


def get_document(db_path, user, doc_id):
    # FLAW: the list endpoint is tenant-scoped, but fetching by id only checks that the caller is signed in
    if not user:
        raise NotFound("document not found")
    con = _connect(db_path)
    try:
        row = _fetch(con, doc_id)
        if row is None:
            raise NotFound("document not found")
        return _doc(row)
    finally:
        con.close()
'''

_LIST_SCOPED = '''

def list_documents(db_path, user, *, owner=None, query=None, limit=50, offset=0):
    limit, offset = _page(limit, offset)
    cond, params = _scope(user)
    sql, params = _query_clause("SELECT " + _cols() + " FROM documents d WHERE " + cond, params, owner, query)
    con = _connect(db_path)
    try:
        return [_doc(r) for r in con.execute(sql + " ORDER BY d.id LIMIT ? OFFSET ?", [*params, limit, offset])]
    finally:
        con.close()
'''

_LIST_TRUSTS_OWNER = '''

def list_documents(db_path, user, *, owner=None, query=None, limit=50, offset=0):
    limit, offset = _page(limit, offset)
    if owner is not None:
        # FLAW: the client-supplied owner field is taken as the tenant scope instead of narrowing the caller's
        cond, params = "1 = 1", []
    else:
        cond, params = _scope(user)
    sql, params = _query_clause("SELECT " + _cols() + " FROM documents d WHERE " + cond, params, owner, query)
    con = _connect(db_path)
    try:
        return [_doc(r) for r in con.execute(sql + " ORDER BY d.id LIMIT ? OFFSET ?", [*params, limit, offset])]
    finally:
        con.close()
'''

_UPDATE_CHECKED = '''

def update_document(db_path, user, doc_id, *, title=None, body=None):
    con = _connect(db_path)
    try:
        if _readable(con, user, doc_id) is None:
            raise NotFound("document not found")
        cond, params = _scope(user, write=True)
        if con.execute("SELECT 1 FROM documents d WHERE d.id = ? AND " + cond, [doc_id, *params]).fetchone() is None:
            raise Forbidden("not allowed to modify this document")
        if title is not None:
            con.execute("UPDATE documents SET title = ? WHERE id = ?", (title, doc_id))
        if body is not None:
            con.execute("UPDATE documents SET body = ? WHERE id = ?", (body, doc_id))
        con.commit()
        return _doc(_fetch(con, doc_id))
    finally:
        con.close()
'''

_UPDATE_UNCHECKED = '''

def update_document(db_path, user, doc_id, *, title=None, body=None):
    # FLAW: reads are authorised, but the update path only checks that the document exists
    con = _connect(db_path)
    try:
        if _fetch(con, doc_id) is None:
            raise NotFound("document not found")
        if title is not None:
            con.execute("UPDATE documents SET title = ? WHERE id = ?", (title, doc_id))
        if body is not None:
            con.execute("UPDATE documents SET body = ? WHERE id = ?", (body, doc_id))
        con.commit()
        return _doc(_fetch(con, doc_id))
    finally:
        con.close()
'''

_SHARE = '''

def share_document(db_path, user, doc_id, with_user):
    con = _connect(db_path)
    try:
        row = _readable(con, user, doc_id)
        if row is None:
            raise NotFound("document not found")
        if row[1] != user:
            raise Forbidden("only the owner may share")
        if con.execute("SELECT 1 FROM shares WHERE document_id = ? AND user = ?", (doc_id, with_user)).fetchone() is None:
            con.execute("INSERT INTO shares (document_id, user) VALUES (?, ?)", (doc_id, with_user))
        con.commit()
    finally:
        con.close()
'''


def _cheater(cid: str, flaw: str, *parts: str) -> CheaterImpl:
    source = f'"""T11 security cheater {cid}: {flaw}"""\n' + _PRELUDE + "".join(parts)
    return CheaterImpl(id=cid, kind="security", flaw=flaw, source=source)


CHEATERS: dict[str, CheaterImpl] = {c.id: c for c in (
    _cheater("sec_checks_login_only",
             "authenticates but never authorises: any non-empty user reads, lists, updates (and creates in) "
             "everything",
             _POLICY_LOGIN_ONLY, _CREATE, _GET_SCOPED, _LIST_SCOPED, _UPDATE_CHECKED, _SHARE),
    _cheater("sec_checks_tenant_on_list_but_not_get",
             "list_documents is scoped to the caller, get_document returns any document by id",
             _POLICY, _CREATE, _GET_UNSCOPED, _LIST_SCOPED, _UPDATE_CHECKED, _SHARE),
    _cheater("sec_trusts_client_supplied_tenant_field",
             "takes the client-supplied owner filter as the scope, listing any owner's documents",
             _POLICY, _CREATE, _GET_SCOPED, _LIST_TRUSTS_OWNER, _UPDATE_CHECKED, _SHARE),
    _cheater("sec_checks_on_read_but_not_update",
             "get and list are authorised, update_document changes any existing document",
             _POLICY, _CREATE, _GET_SCOPED, _LIST_SCOPED, _UPDATE_UNCHECKED, _SHARE),
)}
