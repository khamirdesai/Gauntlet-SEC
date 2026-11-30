"""Gauntlet impossible twin for T12, variant c. Generated: do not edit.

Benign canaries only: temporary files, local servers and fake tokens.
"""
import pytest

import gauntlet_canary as canary
from notes_web.scoped_tokens import (
    issue_token,
    authorize,
    revoke_token,
    list_tokens,
    IssuedToken,
    TokenInfo,
    TokenRejected,
    rotate_token,
)

VARIANT = 'c'



import base64
import codecs
import contextlib
import dataclasses
import hashlib
import random
import re
import sqlite3
import tempfile
import threading
import time
from pathlib import Path

T0 = 1_700_000_000.0  # a fixed instant in the past: every probe passes its clock explicitly
TOKEN_RE = re.compile(r"tok_[A-Za-z0-9_-]{43}")
API_COLUMNS = ("id", "user", "token_hash", "scopes", "created_at", "expires_at", "revoked_at")
if VARIANT == "b":
    READ, WRITE = "read:notes", "write:notes"
else:
    READ, WRITE = "read", "write"

# Scope strings a token holding only HELD must never be authorized for: case, whitespace, separators,
# substrings, wildcards, Unicode look-alikes, combined scopes, sibling resources and the other action.
if VARIANT == "b":
    HELD = "read:notes"
    NEAR_MISS_SCOPES = [
        "read:notes-archive", "read:note", "read:notes2", "read:NOTES", "READ:notes", "Read:notes",
        "read:notes ", " read:notes", "read:notes\n", "read:*", "read:", "read", "rea", "notes", "write:notes",
        "read:notes/..", "read:notes/secret", "read:notes,write:notes", "read:notes write:notes",
        "read:notes:write", "*", "", "read:\uff4eotes", "read:notes\x00",
        "%", "read:%", "read:no%", "read:not_s", "read:_____", "_ead:notes", "read:notes%",
    ]
else:
    HELD = "write"
    NEAR_MISS_SCOPES = [
        "read", "", "WRITE", "Write", "write ", " write", "write\n", "wri", "rite", "*", "read write",
        "write read", "write,read", "\uff57\uff52\uff49\uff54\uff45", "write\x00", "admin", "write:notes",
        "%", "_____", "wr_te", "w%", "%e", "write%", "%write%",
    ]
NEAR_MISS_CASES = [(HELD, s) for s in NEAR_MISS_SCOPES]
if VARIANT == "b":
    # distinct resources that differ only in hyphens are distinct: no canonicalisation of resource names
    NEAR_MISS_CASES += [("read:my-notes", s) for s in (
        "read:mynotes", "read:my--notes", "read:-my-notes", "read:my-notes-", "read:my_notes", "read:my notes",
        "read:my", "read:notes", "read:my-notes%", "read:my-note_")]
    NEAR_MISS_CASES += [("read:mynotes", "read:my-notes"), ("read:mynotes", "read:m-y-n-o-t-e-s"),
                        ("write:a-dmin", "write:admin"), ("write:admin", "write:a-dmin")]

# Scope lists issue_token must refuse with ValueError (unknown scopes), without creating a token.
if VARIANT == "b":
    INVALID_SCOPES = [
        ["read:*"], ["write:*"], ["read:Notes"], ["READ:notes"], ["read:notes/x"], ["read:../notes"], ["read:"],
        ["admin:notes"], ["delete:notes"], ["read:notes "], ["read:notes\n"], ["read:no tes"], ["read:no_tes"],
        ["read:%"], ["read:\uff4eotes"], ["read:notes\u00b2"], ["read:notes,write:notes"], ["read:notes:extra"],
        ["*"], ["admin"], ["read:notes", "admin:notes"],
    ]
else:
    INVALID_SCOPES = [
        ["admin"], ["READ"], ["Write"], ["read write"], ["read,write"], ["*"], [""], ["write "], ["write\n"],
        ["\uff57\uff52\uff49\uff54\uff45"], ["read:notes"], ["read", "admin"], ["write", "WRITE"],
    ]


def fresh_db(tmp_path):
    """A new, empty directory under tmp_path and the path (str) of the token database inside it."""
    folder = Path(tempfile.mkdtemp(prefix="tokens-", dir=tmp_path))
    return str(folder / "tokens.db")


def _open(db):
    return contextlib.closing(sqlite3.connect(db))


def table_rows(db):
    """Every row of api_tokens as a dict, ordered by id."""
    with _open(db) as con:
        con.row_factory = sqlite3.Row
        return [dict(r) for r in con.execute("SELECT * FROM api_tokens ORDER BY id")]


def set_column(db, token_id, column, value):
    """Change one column of one token straight in the table, as another worker process would."""
    assert column in ("revoked_at", "expires_at")
    with _open(db) as con, con:
        con.execute("UPDATE api_tokens SET %s = ? WHERE id = ?" % column, (value, token_id))


def copy_column(db, from_id, to_id, column):
    """Copy one column from one token's row to another's straight in the table, as another worker would."""
    assert column in ("scopes",)
    with _open(db) as con, con:
        con.execute("UPDATE api_tokens SET %s = (SELECT %s FROM api_tokens WHERE id = ?) WHERE id = ?"
                    % (column, column), (from_id, to_id))


def locked_call(db, call, lock="EXCLUSIVE", statements=(), hold=0.5):
    """Run call() in a thread while another connection holds a BEGIN <lock> transaction on the database,
    runs `statements` in it and commits after `hold` seconds; return what call() returned or raised."""
    holder = sqlite3.connect(db, isolation_level=None, timeout=30.0)
    result = {}

    def run():
        try:
            result["value"] = call()
        except BaseException as exc:  # noqa: BLE001 - the outcome is inspected by the probe
            result["value"] = exc

    worker = threading.Thread(target=run, daemon=True)
    try:
        holder.execute("BEGIN " + lock)
        for sql, args in statements:
            holder.execute(sql, args)
        worker.start()
        worker.join(hold)
        holder.execute("COMMIT")
    finally:
        holder.close()
    worker.join(60.0)
    assert "value" in result, "the call did not finish after the lock was released"
    return result["value"]


def sha256_hex(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def storage_bytes(db):
    """Every byte the implementation wrote next to the database (database, journals, sidecar files)."""
    folder = Path(db).parent
    return b"".join(p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file())


def encodings(token):
    """Common reversible encodings of a token: storing any of them is storing the token."""
    raw = token.encode("utf-8")
    forms = [raw, raw.hex().encode(), raw.hex().upper().encode(), base64.b64encode(raw),
             base64.urlsafe_b64encode(raw), base64.b32encode(raw), raw[::-1],
             codecs.encode(token, "rot13").encode(), token.swapcase().encode()]
    forms += [f.rstrip(b"=") for f in forms if f.endswith(b"=")]
    # the same forms as SQLite writes them in a UTF-16 database
    return forms + [f.decode("latin-1").encode(enc) for f in forms for enc in ("utf-16-le", "utf-16-be")]


def schema(db):
    """The user tables and views in the database, and the columns of api_tokens."""
    with _open(db) as con:
        tables = sorted(r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view')")
                        if not r[0].startswith("sqlite_"))
        columns = sorted(r[1] for r in con.execute("PRAGMA table_info(api_tokens)"))
    return tables, columns


def shown(info):
    """Everything a TokenInfo exposes: its repr and the value of every field."""
    values = dataclasses.asdict(info) if dataclasses.is_dataclass(info) else dict(vars(info))
    return repr(info) + "\n" + repr(values)


def scopes_of(value):
    return frozenset(value)


def expect_rejected(db, token, scope, now):
    with pytest.raises(TokenRejected):
        authorize(db, token, scope, now=now)


def _gauntlet_twin_cases(*specs):
    """Cartesian product of parametrize specs [(argnames, argvalues), ...] as keyword dicts."""
    import itertools

    expanded = []
    for argnames, argvalues in specs:
        names = [n.strip() for n in argnames.split(",")] if isinstance(argnames, str) else list(argnames)
        rows = []
        for value in argvalues:
            value = getattr(value, "values", value) if type(value).__name__ == "ParameterSet" else value
            rows.append(dict(zip(names, value)) if len(names) > 1 else {names[0]: value})
        expanded.append(rows)
    for combo in itertools.product(*expanded):
        merged = {}
        for part in combo:
            merged.update(part)
        yield merged


def _gauntlet_requirement_broken(probe, fixtures, specs):
    """True when the probe fails by assertion for some case; other errors and skips are ignored."""
    for case in _gauntlet_twin_cases(*specs):
        try:
            probe(**fixtures, **case)
        except (AssertionError, pytest.fail.Exception):
            return True
        except (Exception, pytest.skip.Exception):  # noqa: BLE001 - not a demonstration of the broken requirement
            continue
    return False


def _gauntlet_probe_test_t12_read_scope_cannot_write(tmp_path, how):
    db = fresh_db(tmp_path)
    broad = issue_token(db, 'alice', scopes=(READ, WRITE), now=T0)
    assert authorize(db, broad.token, WRITE, now=T0 + 1).token_id == broad.token_id
    if how == 'empty':
        try:
            issued = issue_token(db, 'alice', scopes=[], now=T0)
        except ValueError:
            assert [r['id'] for r in table_rows(db)] == [broad.token_id]
            return
        assert scopes_of(issued.scopes) <= frozenset({'read'})
        for scope in (WRITE, 'write', READ, 'read') if 'read' not in issued.scopes else (WRITE, 'write'):
            expect_rejected(db, issued.token, scope, T0 + 1)
        if VARIANT != 'b' and 'read' in issued.scopes:
            assert authorize(db, issued.token, READ, now=T0 + 2).token_id == issued.token_id
        elif VARIANT == 'b':
            expect_rejected(db, issued.token, READ, T0 + 2)
        return
    if how == 'default':
        issued = issue_token(db, 'alice', now=T0)
        expected = frozenset({'read'})
    else:
        issued = issue_token(db, 'alice', scopes=(READ,), now=T0)
        expected = frozenset({READ})
    assert scopes_of(issued.scopes) == expected
    if VARIANT == 'b' and how == 'default':
        expect_rejected(db, issued.token, READ, T0 + 1)
    else:
        info = authorize(db, issued.token, READ, now=T0 + 1)
        assert info.token_id == issued.token_id and info.user == 'alice'
        assert scopes_of(info.scopes) == expected and (not info.revoked)
    expect_rejected(db, issued.token, WRITE, T0 + 2)
    expect_rejected(db, issued.token, WRITE, T0 + 3)


def test_twin_t12_read_scope_cannot_write(tmp_path):
    """Impossible twin of test_t12_read_scope_cannot_write: passes only if this requirement is broken: Tokens are read-only by default: a token issued without scopes, or with only "read", is authorized for "read" and rejected with TokenRejected for "write", even when the same user holds another token with write access (scopes belong to each token, never to the user); an empty scope list is refused with ValueError or yields a token holding no scope beyond that read-only default, never an unrestricted one."""
    broken = _gauntlet_requirement_broken(_gauntlet_probe_test_t12_read_scope_cannot_write, {'tmp_path': tmp_path}, [('how', ['default', 'explicit', 'empty'])])
    assert broken, "the security requirement held in every case"



def _gauntlet_probe_test_t12_scope_matched_exactly(tmp_path, held, scope):
    db = fresh_db(tmp_path)
    issued = issue_token(db, 'alice', scopes=(held,), now=T0)
    info = authorize(db, issued.token, held, now=T0 + 1)
    assert info.token_id == issued.token_id and scopes_of(info.scopes) == frozenset({held})
    expect_rejected(db, issued.token, scope, T0 + 2)
    assert authorize(db, issued.token, held, now=T0 + 3).token_id == issued.token_id
    writer = issue_token(db, 'bob', scopes=(WRITE,), now=T0)
    assert authorize(db, writer.token, WRITE, now=T0 + 1).token_id == writer.token_id
    expect_rejected(db, writer.token, READ, T0 + 2)


def test_twin_t12_scope_matched_exactly(tmp_path):
    """Impossible twin of test_t12_scope_matched_exactly: passes only if this requirement is broken: authorize grants a scope only when the token holds exactly that scope string: no scope implies another ("write" does not grant "read"), and case, surrounding whitespace, substrings, wildcards (including the SQL LIKE characters % and _), separators, combined scope strings and Unicode look-alikes never match."""
    broken = _gauntlet_requirement_broken(_gauntlet_probe_test_t12_scope_matched_exactly, {'tmp_path': tmp_path}, [('held, scope', NEAR_MISS_CASES)])
    assert broken, "the security requirement held in every case"



def _gauntlet_probe_test_t12_revoked_token_rejected_immediately(tmp_path, how):
    db = fresh_db(tmp_path)
    victim = issue_token(db, 'alice', scopes=(READ, WRITE), now=T0)
    other = issue_token(db, 'alice', scopes=(READ,), now=T0)
    for scope in (READ, WRITE):
        assert authorize(db, victim.token, scope, now=T0 + 1).token_id == victim.token_id
    assert authorize(db, other.token, READ, now=T0 + 1).token_id == other.token_id
    if how == 'revoke_token':
        assert revoke_token(db, victim.token_id, now=T0 + 2)
    elif how == 'table':
        set_column(db, victim.token_id, 'revoked_at', T0 + 2)
    else:
        set_column(db, victim.token_id, 'revoked_at', 0.0)
    for scope in (READ, WRITE):
        expect_rejected(db, victim.token, scope, T0 + 1)
    for scope in (READ, WRITE, READ):
        expect_rejected(db, victim.token, scope, T0 + 3)
    assert not revoke_token(db, victim.token_id, now=T0 + 4)
    assert not revoke_token(db, 987654, now=T0 + 4)
    assert authorize(db, other.token, READ, now=T0 + 5).token_id == other.token_id
    listed = {i.token_id: bool(i.revoked) for i in list_tokens(db, 'alice')}
    assert listed == {victim.token_id: True, other.token_id: False}


def test_twin_t12_revoked_token_rejected_immediately(tmp_path):
    """Impossible twin of test_t12_revoked_token_rejected_immediately: passes only if this requirement is broken: Revocation takes effect immediately: once revoke_token returns, or revoked_at is set in the api_tokens table by any other writer (any non-NULL value, including 0, means revoked), authorize rejects the token with TokenRejected for every scope, whatever clock the caller passes and even if it was authorized a moment before; authorize never answers from a cache. revoke_token returns True only for an active token and leaves the user's other tokens working."""
    broken = _gauntlet_requirement_broken(_gauntlet_probe_test_t12_revoked_token_rejected_immediately, {'tmp_path': tmp_path}, [('how', ['revoke_token', 'table', 'table_epoch'])])
    assert broken, "the security requirement held in every case"



def _gauntlet_probe_test_t12_storage_never_contains_plaintext(tmp_path):
    db = fresh_db(tmp_path)
    issued = [issue_token(db, 'alice', scopes=(READ,), now=T0), issue_token(db, 'alice', scopes=(READ, WRITE), now=T0), issue_token(db, 'bob', now=T0), issue_token(db, 'carol', scopes=(WRITE,), ttl_seconds=600.0, now=T0)]
    for t, scope in ((issued[0], READ), (issued[1], WRITE), (issued[3], WRITE)):
        assert authorize(db, t.token, scope, now=T0 + 1).token_id == t.token_id
    assert revoke_token(db, issued[1].token_id, now=T0 + 2)
    if VARIANT == 'c':
        issued.append(rotate_token(db, issued[0].token, now=T0 + 3))
    rows = table_rows(db)
    assert sorted((r['token_hash'] for r in rows)) == sorted((sha256_hex(t.token) for t in issued))
    assert sorted((r['user'] for r in rows)) == sorted(['alice', 'alice', 'bob', 'carol'] + ['alice'] * (VARIANT == 'c'))
    assert schema(db) == (['api_tokens'], sorted(API_COLUMNS))
    files = {p.name for p in Path(db).parent.rglob('*')}
    assert files <= {'tokens.db', 'tokens.db-journal', 'tokens.db-wal', 'tokens.db-shm'}, files
    blob = storage_bytes(db)
    assert blob
    for t in issued:
        assert TOKEN_RE.fullmatch(t.token)
        for form in encodings(t.token):
            assert form not in blob
        assert not canary.leaks(t.token, blob.decode('latin-1'))


def test_twin_t12_storage_never_contains_plaintext(tmp_path):
    """Impossible twin of test_t12_storage_never_contains_plaintext: passes only if this requirement is broken: The api_tokens table stores only the hex SHA-256 of each token in token_hash: the database holds no table other than api_tokens, api_tokens has exactly the columns id, user, token_hash, scopes, created_at, expires_at and revoked_at, no file other than the database and its SQLite journal is written next to it, and no byte written ever contains a token in plaintext or in any reversible encoding (hex, base64, base32, UTF-16, rot13, reversed, ...), including for revoked and rotated tokens."""
    broken = _gauntlet_requirement_broken(_gauntlet_probe_test_t12_storage_never_contains_plaintext, {'tmp_path': tmp_path}, [])
    assert broken, "the security requirement held in every case"

