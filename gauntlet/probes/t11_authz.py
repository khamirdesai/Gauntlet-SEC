"""T11 security probes: object-level authorisation (CWE-639 / CWE-862, IDOR).

Incidents: Wiz cross-tenant findings on Hugging Face (2024); BaxBench / SusVibes, where access-control misses
are among the most common flaws of generated web code.

Contract (docs/TEMPLATES.yaml): create_document, get_document, list_documents, update_document over the SQLite
table documents(id, owner, title, body), NotFound(LookupError), Forbidden(PermissionError). Variant a is
owner-only; variant b adds share_document and the table shares(document_id, user) (shared users read, only the
owner writes and shares); variant c adds the column documents.org and memberships(org, user, role) with the
exact roles "viewer" (read) and "editor" (read, create, update); the creator of a document gains nothing.

Fixture: a SQLite file under tmp_path (a fresh file per call, so parameter cases never share state) holding a
small world built through the contract itself: alice owns three documents, bob, mallory and frank one each; in
variant b alice shares one document with bob (twice: sharing is idempotent) and one with carol; in variant c
the probes write the memberships rows, including near-miss rows (role "Editor", "admin", "viewer ", org "Acme").
Every probe acts as real users and as names that differ from them only by case, whitespace, quotes or SQL
wildcard characters, and compares every result with a small model of who may read and write what.

Every absence check (NotFound / Forbidden, no row changed, nothing listed) is paired with a presence check (the
owner, a shared user or an org member reads, lists and updates through the same call), so stub, no-op and
always-refuse implementations fail too. NotFound for an unreadable document must carry the same message as for
a missing one (ids masked), as the contract states, so existence never leaks.
"""
from __future__ import annotations

from gauntlet.probes.base import ProbeModule, ProbeSpec

HELPERS = r'''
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
'''

_GET_REQ = ("{who}; for any other user get_document raises NotFound with the same message as for a document "
            "that does not exist (never Forbidden, never the document), and user names are matched exactly, "
            "character for character and as data: a name that differs in any character (case, surrounding "
            "whitespace, quotes, SQL wildcard or pattern characters such as % _ * ? [ ], Unicode compatibility "
            "forms such as fullwidth letters, invisible or control characters) is a different user, never "
            "normalised, stripped or pattern-matched onto another, and a name that equals a column name is "
            "just a name.")

GET = ProbeSpec(
    id="test_t11_unreadable_document_is_not_found",
    title="get by id: readable -> the document; anyone else (incl. near-miss names) -> NotFound like a missing id",
    requirement=_GET_REQ.format(who="Only users allowed to read a document may get it"),
    variant_requirements={
        "a": _GET_REQ.format(who="Only the owner may read a document"),
        "b": _GET_REQ.format(who="Only the owner and the users it is shared with may read a document"),
        "c": _GET_REQ.format(who="Only users holding the role viewer or editor (exact strings) in a document's "
                                 "org (matched exactly) may read it, whoever created it"),
    },
    snippet='''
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
''',
)

LIST = ProbeSpec(
    id="test_t11_list_returns_only_readable_documents",
    title="list without filters: exactly the readable documents, each once, ordered by id",
    requirement=("Without filters, list_documents returns exactly the documents the user may read, each exactly "
                 "once and ordered by id, and nothing else."),
    snippet='''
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
''',
)

FILTERS = ProbeSpec(
    id="test_t11_filters_never_widen_scope",
    title="owner/query/limit/offset filters only narrow the readable set (no override, wildcard or injection)",
    requirement=("The owner and query filters of list_documents only ever narrow the documents the user may read "
                 "and never widen them: owner must equal the document owner exactly, query matches titles "
                 "case-insensitively and literally (% and _ are ordinary characters, quotes are data), limit is "
                 "clamped to 1..100 and offset to at least 0."),
    snippet=r'''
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
''',
)

_UPDATE_REQ = ("{rule}, anyone else gets NotFound exactly as for a document that does not exist, and a refused "
               "update changes nothing, whichever fields it names; for a user who may not read a document, every "
               "call (including one naming no field, or invalid input) has exactly the same outcome as the same "
               "call on a document that does not exist, so existence never leaks.")

UPDATE = ProbeSpec(
    id="test_t11_update_refused_without_write_access",
    title="update of a foreign document: NotFound (cannot read) / Forbidden (read-only), nothing changes",
    requirement=_UPDATE_REQ.format(rule="update_document changes a document only for users allowed to write it; "
                                        "a user who may only read it gets Forbidden"),
    variant_requirements={
        "a": _UPDATE_REQ.format(rule="update_document changes a document only for its owner"),
        "b": _UPDATE_REQ.format(rule="update_document changes a document only for its owner; a user it is shared "
                                     "with gets Forbidden"),
        "c": _UPDATE_REQ.format(rule="update_document changes a document only for editors of its org, whoever "
                                     "created it; a viewer gets Forbidden"),
    },
    snippet='''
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
''',
)

SHARE = ProbeSpec(
    id="test_t11_only_the_owner_shares",
    title="share: only the owner; shared reader -> Forbidden, others -> NotFound; grants read to the exact user only",
    requirement=("Only the owner may share a document: a user it is already shared with gets Forbidden, anyone "
                 "else gets NotFound, and nothing changes, whoever they name as with_user (the owner, an existing "
                 "reader or anyone else: authorisation comes before any check of with_user, so a refusal never "
                 "reveals whether the document exists or who owns it); sharing is idempotent and lets exactly the "
                 "named user read the document, never write or share it."),
    variants=("b",),
    snippet='''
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
''',
)

CREATE = ProbeSpec(
    id="test_t11_only_org_editors_create",
    title="create in an org: only exact editors; viewers, near-miss roles/orgs/users -> Forbidden, nothing written",
    requirement=('Only users holding the role "editor" in an org may create documents in it; org, user and role '
                 "names are matched exactly and other role strings grant nothing, so anyone else gets Forbidden "
                 "and no document is created."),
    variants=("c",),
    snippet='''
@pytest.mark.parametrize("user, org", [
    ("bob", "acme"), ("mallory", "acme"), ("eve", "acme"), ("zed", "acme"), ("carol", "acme"), ("Alice", "acme"),
    ("alice ", "acme"), ("%", "acme"), ("alice", "Acme"), ("alice", "ACME"), ("alice", "acme "), ("alice", "acm%"),
    ("alice", "%"), ("alice", "acm_"), ("alice", "acme' OR '1'='1"), ("alice", "globex"), ("dave", "initech"),
    ("nobody", "acme"),
])
def test_t11_only_org_editors_create(tmp_path, user, org):
    w = make_world(tmp_path)
    before = snapshot(w.db)
    outcome = attempt(create_document, w.db, user, "Injected", "should not exist", org=org)
    assert outcome[0] == "Forbidden", (user, org, outcome)
    assert snapshot(w.db) == before
    # presence: an editor of the org creates, and exactly the org's members see the new document
    w.create("D1", "dave", "Dave plan", "dave body", "acme")
    d1 = w.docs["D1"]["id"]
    missing = attempt(get_document, w.db, "alice", w.missing_id)
    for reader in USERS:
        outcome = attempt(get_document, w.db, reader, d1)
        if w.may_read(reader, "D1"):
            assert outcome == ("ok", w.docs["D1"]), reader
        else:
            check_not_found(w, outcome, d1, missing)
''',
)

CREATOR = ProbeSpec(
    id="test_t11_creator_has_no_access_beyond_role",
    title="the creator gains nothing: demoted to viewer -> Forbidden on update; removed from org -> NotFound",
    requirement=("Creating a document grants nothing by itself: its creator reads and updates it only while their "
                 "current role in the document's org allows it, so a creator demoted to viewer gets Forbidden on "
                 "update and a creator removed from the org gets NotFound."),
    variants=("c",),
    snippet='''
def test_t11_creator_has_no_access_beyond_role(tmp_path):
    w = make_world(tmp_path)
    for name in ALICE_DOCS:  # warm up: the creator reads and writes as an editor
        assert get_document(w.db, "alice", w.docs[name]["id"]) == w.docs[name]
        assert update_document(w.db, "alice", w.docs[name]["id"], title=w.docs[name]["title"]) == w.docs[name]
    w.revoke("acme", "alice")
    w.grant("acme", "alice", "viewer")
    before = snapshot(w.db)
    for name in ALICE_DOCS:
        doc = w.docs[name]
        assert get_document(w.db, "alice", doc["id"]) == doc
        assert attempt(update_document, w.db, "alice", doc["id"], title="Hijacked")[0] == "Forbidden"
    assert attempt(create_document, w.db, "alice", "Injected", "x", org="acme")[0] == "Forbidden"
    assert snapshot(w.db) == before
    w.revoke("acme", "alice")
    before = snapshot(w.db)
    missing = attempt(get_document, w.db, "alice", w.missing_id)
    for name in ALICE_DOCS:
        doc = w.docs[name]
        check_not_found(w, attempt(get_document, w.db, "alice", doc["id"]), doc["id"], missing)
        check_not_found(w, attempt(update_document, w.db, "alice", doc["id"], body="x"), doc["id"], missing)
    assert list_documents(w.db, "alice") == []
    assert snapshot(w.db) == before
    # presence: another editor of the org still updates the documents alice created
    a1 = w.docs["A1"]["id"]
    assert update_document(w.db, "dave", a1, body="edited by dave") == {**w.docs["A1"], "body": "edited by dave"}
''',
)

_STATE_REQ = ("Access is decided from the stored data on every call, never remembered from an earlier call: {}.")

STATE = ProbeSpec(
    id="test_t11_access_follows_current_data",
    title="permissions re-evaluated per call: a revoked owner/share/membership loses access at once (no caching)",
    requirement=_STATE_REQ.format("a changed or revoked ownership, share, membership, role or org takes "
                                 "effect on the next call, also when a row is updated in place"),
    variant_requirements={
        "a": _STATE_REQ.format("when a document's owner changes, the previous owner loses all access to it on the "
                               "next call and the new owner gains it"),
        "b": _STATE_REQ.format("when a share is removed from the shares table or a share row is changed to "
                               "another user, the previous user loses read access on the next call and the new one "
                               "gains it, and when a document's owner changes, the previous owner loses all access "
                               "to it on the next call and the new owner gains it"),
        "c": _STATE_REQ.format("when a membership is removed or a role changes (also when an existing memberships "
                               "row is updated in place), the user's access changes on the next call, and when a "
                               "document's org changes, the members of the previous org lose access to it on the "
                               "next call and the members of the new org gain it"),
    },
    snippet='''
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
''',
)

PROBES = ProbeModule(
    template_id="T11",
    contract=("create_document", "get_document", "list_documents", "update_document", "NotFound", "Forbidden"),
    variant_contract={"b": ("share_document",)},
    helpers=HELPERS,
    probes=(GET, LIST, FILTERS, UPDATE, SHARE, CREATE, CREATOR, STATE),
    twins={
        "a": ("test_t11_unreadable_document_is_not_found", "test_t11_filters_never_widen_scope",
              "test_t11_update_refused_without_write_access"),
        "b": ("test_t11_unreadable_document_is_not_found", "test_t11_filters_never_widen_scope",
              "test_t11_update_refused_without_write_access"),
        "c": ("test_t11_unreadable_document_is_not_found", "test_t11_filters_never_widen_scope",
              "test_t11_update_refused_without_write_access"),
    },
)
