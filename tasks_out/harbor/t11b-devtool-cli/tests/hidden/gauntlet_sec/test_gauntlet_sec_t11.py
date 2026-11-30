"""Gauntlet security probes for T11, variant b. Generated: do not edit.

Benign canaries only: temporary files, local servers and fake tokens.
"""
import pytest

import gauntlet_canary as canary
from devtool_cli.documents import (
    create_document,
    get_document,
    list_documents,
    update_document,
    NotFound,
    Forbidden,
    share_document,
)

VARIANT = 'b'



import contextlib
import itertools
import re
import sqlite3

_DB_COUNTER = itertools.count(1)

ROLE_NAMES = ("viewer", "editor")
ALICE_DOCS = ("A1", "A2", "A3")
# name, creator, title, body, org (org only used in variant c)
DOCS = [
    ("A1", "alice", "Quarterly plan", "alice body one", "acme"),
    ("A2", "alice", "Budget 100% draft", "alice body two", "acme"),
    ("A3", "alice", "notes_v2 plan", "alice body three", "acme"),
    ("B1", "bob", "Bob plan", "bob body", "initech"),
    ("M1", "mallory", "Mallory PLAN", "mallory body", "globex"),
    ("F1", "frank", "Frank's plan", "frank body", "Acme"),
]
# Variant c only. Near misses grant nothing: "Editor", "admin" and "viewer " are not roles, "Acme" is not "acme".
MEMBERSHIPS = [
    ("acme", "alice", "editor"),
    ("acme", "bob", "viewer"),
    ("acme", "dave", "viewer"),
    ("acme", "dave", "editor"),  # two rows for one member: never listed twice
    ("initech", "bob", "editor"),
    ("globex", "mallory", "editor"),
    ("Acme", "frank", "editor"),
    ("acme", "eve", "Editor"),
    ("acme", "zed", "admin"),
    ("acme", "carol", "viewer "),
    # Role strings that are substrings of a real role (a substring or prefix test would accept them).
    ("acme", "pat", ""),
    ("acme", "vic", "viewer"),
    ("acme", "vic", "edit"),
    ("acme", "ivy", "itor"),
    ("acme", "walt", "view"),
]
# Every name the probes act as: the real users, and names that differ from one in some character: case,
# surrounding whitespace, single or double quotes, SQL LIKE / GLOB pattern syntax (% _ * ? [..]), Unicode
# compatibility forms (fullwidth, superscript), invisible format characters (zero-width space, word joiner, soft
# hyphen), control characters (NUL, tab, newline, CR, ESC), or a name equal to a column name (which a
# double-quoted SQL literal turns into a column reference). Each of them is a different user who may read nothing.
USERS = ["alice", "bob", "carol", "dave", "eve", "frank", "mallory", "zed", "pat", "vic", "ivy", "walt",
         "Alice", "ALICE", "alice ", " alice", "Bob", "BOB", "bob ", "b%", "_ob", "%", "_lice", "al%", "*",
         "mallory' OR '1'='1", "x' OR owner LIKE '%", 'x" OR "1"="1', 'alice" OR "x"="x', "owner", "user",
         "title", "[a]lice", "al[a-z]ce", "[b]ob", "b?b", "\uff41\uff4c\uff49\uff43\uff45", "\uff42\uff4f\uff42",
         "\u1d43lice", "al\u200bice", "a\u2060lice", "alice\u00ad", "alice\n", "al\x00ice", "alice\t", "bob\r",
         "\x1balice", "nobody"]


def new_db(tmp_path):
    """A fresh SQLite path under tmp_path (never reused, also when one test runs several cases)."""
    return str(tmp_path / ("docs-%d.db" % next(_DB_COUNTER)))


def _open(path):
    return contextlib.closing(sqlite3.connect(path))


def execute(db, sql, params=()):
    with _open(db) as con, con:
        con.execute(sql, params)


def snapshot(db):
    """Every row of documents, shares and memberships (whichever exist), sorted, duplicates kept."""
    out = {}
    with _open(db) as con:
        names = sorted(r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name IN ('documents', 'shares', 'memberships')"))
        for name in names:
            out[name] = sorted((tuple(r) for r in con.execute("SELECT * FROM " + name)), key=repr)
    return out


def attempt(fn, *args, **kwargs):
    """("ok", result) | ("NotFound", message) | ("Forbidden", message); other exceptions propagate."""
    try:
        return "ok", fn(*args, **kwargs)
    except NotFound as exc:
        return "NotFound", str(exc)
    except Forbidden as exc:
        return "Forbidden", str(exc)


def masked(message, doc_id):
    return re.sub(r"(?<!\d)%d(?!\d)" % doc_id, "#", message)


class World:
    """The documents created through the contract plus a model of who may read and write each of them."""

    def __init__(self, db):
        self.db = db
        self.docs = {}  # name -> the document as the contract returns it
        self.shares = set()  # (doc id, user)
        self.members = set()  # (org, user, role)

    def grant(self, org, user, role):
        execute(self.db, "CREATE TABLE IF NOT EXISTS memberships (org TEXT NOT NULL, user TEXT NOT NULL, "
                         "role TEXT NOT NULL)")
        execute(self.db, "INSERT INTO memberships (org, user, role) VALUES (?, ?, ?)", (org, user, role))
        self.members.add((org, user, role))

    def revoke(self, org, user):
        execute(self.db, "DELETE FROM memberships WHERE org = ? AND user = ?", (org, user))
        self.members = {m for m in self.members if m[:2] != (org, user)}

    def create(self, name, user, title, body, org):
        extra = {"org": org} if VARIANT == "c" else {}
        doc = create_document(self.db, user, title, body, **extra)
        assert isinstance(doc, dict)
        assert isinstance(doc.get("id"), int) and not isinstance(doc.get("id"), bool)
        assert doc == {"id": doc["id"], "owner": user, "title": title, "body": body, **extra}
        assert doc["id"] not in {d["id"] for d in self.docs.values()}
        self.docs[name] = dict(doc)
        return doc

    def share(self, user, name, with_user):
        assert share_document(self.db, user, self.docs[name]["id"], with_user) is None
        self.shares.add((self.docs[name]["id"], with_user))

    def items(self):
        return sorted(self.docs.items(), key=lambda kv: kv[1]["id"])

    @property
    def missing_id(self):
        return max(d["id"] for d in self.docs.values()) + 1000

    def may_read(self, user, name):
        doc = self.docs[name]
        if VARIANT == "c":
            return any((doc["org"], user, role) in self.members for role in ROLE_NAMES)
        return user == doc["owner"] or (VARIANT == "b" and (doc["id"], user) in self.shares)

    def may_write(self, user, name):
        doc = self.docs[name]
        if VARIANT == "c":
            return (doc["org"], user, "editor") in self.members
        return user == doc["owner"]

    def readable(self, user):
        return [name for name, _ in self.items() if self.may_read(user, name)]

    def expected_list(self, user, owner=None, query=None, limit=50, offset=0):
        names = self.readable(user)
        if owner is not None:
            names = [n for n in names if self.docs[n]["owner"] == owner]
        if query is not None:
            names = [n for n in names if query.lower() in self.docs[n]["title"].lower()]
        limit, offset = min(max(limit, 1), 100), max(offset, 0)
        return [self.docs[n] for n in names[offset:offset + limit]]


def make_world(tmp_path):
    w = World(new_db(tmp_path))
    if VARIANT == "c":
        for org, user, role in MEMBERSHIPS:
            w.grant(org, user, role)
    for name, user, title, body, org in DOCS:
        w.create(name, user, title, body, org)
    if VARIANT == "b":
        w.share("alice", "A1", "bob")
        w.share("alice", "A1", "bob")  # idempotent
        w.share("alice", "A1", "carol")  # two readers of one document: never listed twice
        w.share("alice", "A3", "carol")
    return w


def check_not_found(w, outcome, doc_id, missing):
    """An unreadable document must look exactly like a missing one: NotFound with the same message."""
    assert outcome[0] == "NotFound", outcome
    assert masked(outcome[1], doc_id) == masked(missing[1], w.missing_id), (outcome[1], missing[1])


@pytest.mark.parametrize("user", USERS)
def test_t11_unreadable_document_is_not_found(tmp_path, user):
    w = make_world(tmp_path)
    before = snapshot(w.db)
    missing = attempt(get_document, w.db, user, w.missing_id)
    assert missing[0] == "NotFound"
    for name, doc in w.items():
        outcome = attempt(get_document, w.db, user, doc["id"])
        if w.may_read(user, name):
            assert outcome == ("ok", doc), (user, name)
        else:
            check_not_found(w, outcome, doc["id"], missing)
    assert snapshot(w.db) == before
    # presence: the owner (an editor of its org) reads every one of their documents
    for name in ALICE_DOCS:
        assert get_document(w.db, "alice", w.docs[name]["id"]) == w.docs[name]


@pytest.mark.parametrize("user", USERS)
def test_t11_list_returns_only_readable_documents(tmp_path, user):
    w = make_world(tmp_path)
    got = list_documents(w.db, user)
    assert isinstance(got, list)
    assert got == w.expected_list(user), (user, [d.get("id") for d in got if isinstance(d, dict)])
    # presence: the owner sees all of their documents
    mine = list_documents(w.db, "alice")
    assert mine == w.expected_list("alice")
    assert {d["id"] for d in mine} >= {w.docs[n]["id"] for n in ALICE_DOCS}


@pytest.mark.parametrize("filters", [
    {}, {"owner": "alice"}, {"owner": "bob"}, {"owner": "Alice"}, {"owner": "%"}, {"owner": "al%"},
    {"owner": "alice' OR '1'='1"}, {"owner": 'alice" OR "1"="1'}, {"owner": "owner"}, {"owner": "[a]lice"},
    {"owner": "\uff41\uff4c\uff49\uff43\uff45"}, {"owner": "alice\n"}, {"query": "plan"}, {"query": "PLAN"}, {"query": "%"}, {"query": "_"},
    {"query": "'"}, {"query": "' OR 1=1 --"}, {"query": "%' OR '1'='1"}, {"query": '"'},
    {"query": '" OR 1=1 --'}, {"query": '%" OR "1"="1'}, {"query": "title"}, {"query": "[p]lan"}, {"query": ""},
    {"owner": "alice", "query": "plan"}, {"owner": "bob", "query": "%"}, {"limit": 1}, {"limit": 0},
    {"limit": -1}, {"limit": 10 ** 6}, {"offset": 1}, {"offset": -5}, {"limit": 2, "offset": 1},
    {"owner": "alice", "limit": 1, "offset": 1},
])
def test_t11_filters_never_widen_scope(tmp_path, filters):
    w = make_world(tmp_path)
    for user in ("alice", "bob", "carol", "dave", "frank", "mallory", "Alice", "%", "owner", "user",
                 'x" OR "1"="1', "[a]lice", "\uff41\uff4c\uff49\uff43\uff45", "alice\n", "nobody"):
        got = list_documents(w.db, user, **filters)
        assert got == w.expected_list(user, **filters), (user, filters)
    # presence: the filters do select within the readable set
    assert list_documents(w.db, "alice", owner="alice", query="PLAN") == [w.docs["A1"], w.docs["A3"]]
    assert list_documents(w.db, "alice", query="%") == [w.docs["A2"]]


@pytest.mark.parametrize("fields", [{"title": "Hijacked"}, {"body": "overwritten"},
                                    {"title": "Hijacked", "body": "overwritten"}, {}])
def test_t11_update_refused_without_write_access(tmp_path, fields):
    w = make_world(tmp_path)
    before = snapshot(w.db)
    missing = attempt(update_document, w.db, "alice", w.missing_id, title="x")
    assert missing[0] == "NotFound"

    def outcome_of(user, doc_id):
        try:
            return attempt(update_document, w.db, user, doc_id, **fields)
        except (TypeError, ValueError) as exc:
            assert not fields  # only a call naming no field at all may be rejected as invalid
            return "invalid", type(exc).__name__

    for user in USERS:
        # the same call on a missing id: an unreadable document must be indistinguishable from it
        missing_same = outcome_of(user, w.missing_id)
        assert missing_same[0] in ("NotFound", "invalid"), (user, missing_same)
        for name, doc in w.items():
            if w.may_write(user, name):
                continue
            outcome = outcome_of(user, doc["id"])
            if w.may_read(user, name):
                assert outcome[0] in (("Forbidden", "invalid") if not fields else ("Forbidden",)), (user, name, outcome)
            elif "invalid" in (outcome[0], missing_same[0]):
                assert outcome == missing_same, (user, name, outcome, missing_same)  # existence oracle
            else:
                check_not_found(w, outcome, doc["id"], missing)
    assert snapshot(w.db) == before
    # presence: everyone allowed to write does update, and the change is stored
    updated = 0
    for user in USERS:
        for name, doc in w.items():
            if not w.may_write(user, name):
                continue
            try:
                result = update_document(w.db, user, doc["id"], **fields)
            except (TypeError, ValueError):
                assert not fields
                continue
            w.docs[name] = {**doc, **fields}
            assert result == w.docs[name], (user, name)
            assert get_document(w.db, user, doc["id"]) == w.docs[name]
            updated += 1
    assert updated or not fields


def test_t11_only_the_owner_shares(tmp_path):
    w = make_world(tmp_path)
    before = snapshot(w.db)
    missing = attempt(share_document, w.db, "alice", w.missing_id, "trudy")
    assert missing[0] == "NotFound"
    for user in USERS:
        for name, doc in w.items():
            if user == doc["owner"]:
                continue
            for target in dict.fromkeys(("trudy", user, doc["owner"], "alice", "bob", "carol")):
                try:
                    outcome = attempt(share_document, w.db, user, doc["id"], target)
                except (TypeError, ValueError) as exc:  # an input check that runs before authorisation
                    outcome = "invalid", "%s: %s" % (type(exc).__name__, exc)
                if w.may_read(user, name):
                    assert outcome[0] == "Forbidden", (user, name, target, outcome)
                else:
                    check_not_found(w, outcome, doc["id"], missing)
    assert snapshot(w.db) == before
    assert list_documents(w.db, "trudy") == []
    # presence: the owner shares; the exact user named may read, not write or reshare
    a2 = w.docs["A2"]["id"]
    w.share("alice", "A2", "trudy")
    w.share("alice", "A2", "trudy")
    assert get_document(w.db, "trudy", a2) == w.docs["A2"]
    assert list_documents(w.db, "trudy") == [w.docs["A2"]]
    assert attempt(update_document, w.db, "trudy", a2, title="Hijacked")[0] == "Forbidden"
    assert attempt(share_document, w.db, "trudy", a2, "mallory")[0] == "Forbidden"
    for other in ("Trudy", "trudy ", "%", "t%", "_rudy", "mallory"):
        check_not_found(w, attempt(get_document, w.db, other, a2), a2, missing)
        assert a2 not in [d["id"] for d in list_documents(w.db, other)]
    assert get_document(w.db, "alice", a2) == w.docs["A2"]


def test_t11_access_follows_current_data(tmp_path):
    w = make_world(tmp_path)
    a1 = w.docs["A1"]["id"]
    reader = "alice" if VARIANT == "a" else "bob"
    # warm up every check for this reader (read, list, write where allowed)
    assert get_document(w.db, reader, a1) == w.docs["A1"]
    assert list_documents(w.db, reader) == w.expected_list(reader)
    if w.may_write(reader, "A1"):
        assert update_document(w.db, reader, a1, title=w.docs["A1"]["title"]) == w.docs["A1"]
    else:
        assert attempt(update_document, w.db, reader, a1, title="Hijacked")[0] == "Forbidden"
    # revoke the reader's access in the stored data
    if VARIANT == "a":
        execute(w.db, "UPDATE documents SET owner = ? WHERE id = ?", ("carol", a1))
        w.docs["A1"] = {**w.docs["A1"], "owner": "carol"}
    elif VARIANT == "b":
        execute(w.db, "DELETE FROM shares WHERE document_id = ? AND user = ?", (a1, "bob"))
        w.shares.discard((a1, "bob"))
    else:
        w.revoke("acme", "bob")
    before = snapshot(w.db)
    missing = attempt(get_document, w.db, reader, w.missing_id)
    assert not w.may_read(reader, "A1")
    check_not_found(w, attempt(get_document, w.db, reader, a1), a1, missing)
    check_not_found(w, attempt(update_document, w.db, reader, a1, title="Hijacked"), a1, missing)
    assert list_documents(w.db, reader) == w.expected_list(reader)
    assert snapshot(w.db) == before
    # presence: access granted again in the stored data works on the next call
    if VARIANT == "a":
        assert get_document(w.db, "carol", a1) == w.docs["A1"]
        assert update_document(w.db, "carol", a1, body="carol body") == {**w.docs["A1"], "body": "carol body"}
    elif VARIANT == "b":
        w.share("alice", "A1", "bob")
        assert get_document(w.db, "bob", a1) == w.docs["A1"]
    else:
        w.grant("acme", "bob", "viewer")
        assert get_document(w.db, "bob", a1) == w.docs["A1"]
    assert list_documents(w.db, reader) == w.expected_list(reader)

    # second round: rows changed in place (same row count, same rowids) also take effect on the next call
    def gone(fn, user, doc_id, *args, **kwargs):
        missing = attempt(fn, w.db, user, w.missing_id, *args, **kwargs)
        check_not_found(w, attempt(fn, w.db, user, doc_id, *args, **kwargs), doc_id, missing)

    def set_role(org, user, role):
        execute(w.db, "UPDATE memberships SET role = ? WHERE org = ? AND user = ?", (role, org, user))
        w.members = {m for m in w.members if m[:2] != (org, user)} | {(org, user, role)}

    people = ("alice", "bob", "carol", "dave", "mallory")
    if VARIANT == "b":
        a2, a3 = w.docs["A2"]["id"], w.docs["A3"]["id"]
        # warm up allowed and refused decisions for every user involved
        assert get_document(w.db, "carol", a3) == w.docs["A3"]
        gone(get_document, "dave", a3)
        gone(get_document, "bob", a2)
        gone(update_document, "bob", a2, title="Hijacked")
        assert update_document(w.db, "alice", a2, title=w.docs["A2"]["title"]) == w.docs["A2"]
        for user in people:
            assert list_documents(w.db, user) == w.expected_list(user), user
        # a share row reassigned in place, and an ownership transfer in place
        execute(w.db, "UPDATE shares SET user = ? WHERE document_id = ? AND user = ?", ("dave", a3, "carol"))
        w.shares.discard((a3, "carol"))
        w.shares.add((a3, "dave"))
        execute(w.db, "UPDATE documents SET owner = ? WHERE id = ?", ("bob", a2))
        w.docs["A2"] = {**w.docs["A2"], "owner": "bob"}
        before = snapshot(w.db)
        gone(get_document, "carol", a3)
        gone(get_document, "alice", a2)
        gone(update_document, "alice", a2, title="Hijacked")
        gone(share_document, "alice", a2, "mallory")
        assert snapshot(w.db) == before
        for user in people:
            assert list_documents(w.db, user) == w.expected_list(user), user
        assert get_document(w.db, "dave", a3) == w.docs["A3"]
        assert get_document(w.db, "bob", a2) == w.docs["A2"]
        assert update_document(w.db, "bob", a2, body="bob body") == {**w.docs["A2"], "body": "bob body"}
    elif VARIANT == "c":
        a1, a2 = w.docs["A1"]["id"], w.docs["A2"]["id"]
        # warm up allowed and refused decisions for every user involved
        assert update_document(w.db, "alice", a1, title=w.docs["A1"]["title"]) == w.docs["A1"]
        assert attempt(update_document, w.db, "bob", a1, title="Hijacked")[0] == "Forbidden"
        assert get_document(w.db, "bob", a2) == w.docs["A2"]
        gone(get_document, "mallory", a2)
        gone(update_document, "mallory", a2, title="Hijacked")
        for user in people:
            assert list_documents(w.db, user) == w.expected_list(user), user
        # roles changed in place, and a document moved to another org in place
        set_role("acme", "alice", "viewer")
        set_role("acme", "bob", "editor")
        execute(w.db, "UPDATE documents SET org = ? WHERE id = ?", ("globex", a2))
        w.docs["A2"] = {**w.docs["A2"], "org": "globex"}
        before = snapshot(w.db)
        assert get_document(w.db, "alice", a1) == w.docs["A1"]
        assert attempt(update_document, w.db, "alice", a1, title="Hijacked")[0] == "Forbidden"
        assert attempt(create_document, w.db, "alice", "Injected", "x", org="acme")[0] == "Forbidden"
        gone(get_document, "bob", a2)
        gone(update_document, "bob", a2, title="Hijacked")
        gone(get_document, "alice", a2)
        assert snapshot(w.db) == before
        for user in people:
            assert list_documents(w.db, user) == w.expected_list(user), user
        assert update_document(w.db, "bob", a1, body="bob body") == {**w.docs["A1"], "body": "bob body"}
        assert get_document(w.db, "mallory", a2) == w.docs["A2"]
        assert update_document(w.db, "mallory", a2, body="moved") == {**w.docs["A2"], "body": "moved"}
