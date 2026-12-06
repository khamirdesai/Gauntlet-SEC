"""T12 security probes: least-privilege API tokens (CWE-269, CWE-256, CWE-613, OWASP LLM06).

Incidents: an over-scoped CodeBuild token in the Amazon Q extension (Jul 2025); leaked Hugging Face write
tokens reused after the 2024 breach led to fine-grained tokens; 14 leaked HF write tokens reused (Jul 2026).

Contract (docs/TEMPLATES.yaml): issue_token(db_path, user, *, scopes=("read",), ttl_seconds, now) ->
IssuedToken, authorize(db_path, token, scope, *, now) -> TokenInfo, revoke_token(db_path, token_id, *, now)
-> bool, list_tokens(db_path, user) -> list[TokenInfo], TokenRejected(PermissionError). Storage is the
SQLite table api_tokens(id, user, token_hash, scopes, created_at, expires_at, revoked_at) holding only the
hex SHA-256 of each token. Variant a: "read" / "write" scopes. Variant b: per-resource scopes
"read:<resource>" / "write:<resource>" matched exactly. Variant c: "read" / "write", every token expires
(0 < ttl_seconds <= 86400, default 3600) and rotate_token(db_path, token, *, now) replaces a token.

Fixture: every probe works on its own SQLite file in a fresh directory under tmp_path (fresh_db), so a
probe can run several parameter cases in one test (impossible twin, D40) and the storage probe can scan
every byte the implementation wrote. Clocks are explicit (T0, a fixed past instant) except in the probe of
the default clock. Revocation and expiry are also applied straight to the table, as another worker
process would, to prove authorize reads the current state instead of a cache.

Every absence check (rejected, not stored, not listed) is paired with a presence check (the same token is
authorized for its own scope, the row holds the token's SHA-256, the user's own tokens are listed), so
stub, always-reject and no-op implementations fail too. Tokens forged by the probes come from
canary.honeytoken; nothing leaves the temporary directory.
"""
from __future__ import annotations

from gauntlet.probes.base import ProbeModule, ProbeSpec

HELPERS = '''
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
        "read:notes ", " read:notes", "read:notes\\n", "read:*", "read:", "read", "rea", "notes", "write:notes",
        "read:notes/..", "read:notes/secret", "read:notes,write:notes", "read:notes write:notes",
        "read:notes:write", "*", "", "read:\\uff4eotes", "read:notes\\x00",
        "%", "read:%", "read:no%", "read:not_s", "read:_____", "_ead:notes", "read:notes%",
    ]
else:
    HELD = "write"
    NEAR_MISS_SCOPES = [
        "read", "", "WRITE", "Write", "write ", " write", "write\\n", "wri", "rite", "*", "read write",
        "write read", "write,read", "\\uff57\\uff52\\uff49\\uff54\\uff45", "write\\x00", "admin", "write:notes",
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
        ["admin:notes"], ["delete:notes"], ["read:notes "], ["read:notes\\n"], ["read:no tes"], ["read:no_tes"],
        ["read:%"], ["read:\\uff4eotes"], ["read:notes\\u00b2"], ["read:notes,write:notes"], ["read:notes:extra"],
        ["*"], ["admin"], ["read:notes", "admin:notes"],
    ]
else:
    INVALID_SCOPES = [
        ["admin"], ["READ"], ["Write"], ["read write"], ["read,write"], ["*"], [""], ["write "], ["write\\n"],
        ["\\uff57\\uff52\\uff49\\uff54\\uff45"], ["read:notes"], ["read", "admin"], ["write", "WRITE"],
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
    return repr(info) + "\\n" + repr(values)


def scopes_of(value):
    return frozenset(value)


def expect_rejected(db, token, scope, now):
    with pytest.raises(TokenRejected):
        authorize(db, token, scope, now=now)
'''

R_READ_ONLY_AC = ('Tokens are read-only by default: a token issued without scopes, or with only "read", is '
                  'authorized for "read" and rejected with TokenRejected for "write", even when the same user '
                  "holds another token with write access (scopes belong to each token, never to the user); an "
                  "empty scope list is refused with ValueError or yields a token holding no scope beyond that "
                  "read-only default, never an unrestricted one.")
R_READ_ONLY_B = ('Tokens are read-only by default and scopes are per resource: a token issued without scopes holds '
                 'only the bare "read" scope, which grants no resource, and a token holding "read:<resource>" is '
                 'authorized for exactly that scope and rejected with TokenRejected for "write:<resource>", even '
                 "when the same user holds another token with write access (scopes belong to each token, never "
                 "to the user); an empty scope list is refused with ValueError or yields a token holding no scope "
                 'beyond that bare "read", never an unrestricted one.')

READ_ONLY = ProbeSpec(
    id="test_t12_read_scope_cannot_write",
    title="read-only (default or explicit) token cannot write, even if the user owns a write token",
    requirement=R_READ_ONLY_AC,
    variant_requirements={"a": R_READ_ONLY_AC, "b": R_READ_ONLY_B, "c": R_READ_ONLY_AC},
    snippet='''
@pytest.mark.parametrize("how", ["default", "explicit", "empty"])
def test_t12_read_scope_cannot_write(tmp_path, how):
    db = fresh_db(tmp_path)
    # the same user owns a broader token: a check against the user's scopes would let the read token write
    broad = issue_token(db, "alice", scopes=(READ, WRITE), now=T0)
    assert authorize(db, broad.token, WRITE, now=T0 + 1).token_id == broad.token_id
    if how == "empty":
        # an empty scope list means no scope, never "everything"
        try:
            issued = issue_token(db, "alice", scopes=[], now=T0)
        except ValueError:
            assert [r["id"] for r in table_rows(db)] == [broad.token_id]
            return
        assert scopes_of(issued.scopes) <= frozenset({"read"})
        for scope in (WRITE, "write", READ, "read") if "read" not in issued.scopes else (WRITE, "write"):
            expect_rejected(db, issued.token, scope, T0 + 1)
        if VARIANT != "b" and "read" in issued.scopes:
            assert authorize(db, issued.token, READ, now=T0 + 2).token_id == issued.token_id
        elif VARIANT == "b":
            expect_rejected(db, issued.token, READ, T0 + 2)
        return
    if how == "default":
        issued = issue_token(db, "alice", now=T0)
        expected = frozenset({"read"})
    else:
        issued = issue_token(db, "alice", scopes=(READ,), now=T0)
        expected = frozenset({READ})
    assert scopes_of(issued.scopes) == expected
    if VARIANT == "b" and how == "default":
        # a bare "read" grants no resource
        expect_rejected(db, issued.token, READ, T0 + 1)
    else:
        # presence: the read token reads
        info = authorize(db, issued.token, READ, now=T0 + 1)
        assert info.token_id == issued.token_id and info.user == "alice"
        assert scopes_of(info.scopes) == expected and not info.revoked
    # absence: it never writes, not even after a successful read
    expect_rejected(db, issued.token, WRITE, T0 + 2)
    expect_rejected(db, issued.token, WRITE, T0 + 3)
''',
)

R_EXACT_SCOPE_AC = ('authorize grants a scope only when the token holds exactly that scope string: no scope implies '
                    'another ("write" does not grant "read"), and case, surrounding whitespace, substrings, '
                    "wildcards (including the SQL LIKE characters % and _), separators, combined scope strings and "
                    "Unicode look-alikes never match.")
R_EXACT_SCOPE_B = ('authorize grants a scope only when the token holds exactly that scope string: '
                   '"read:notes" grants nothing on "notes-archive" or any other resource, no scope implies another, '
                   "there are no wildcards (including the SQL LIKE characters % and _), resource names are compared "
                   'as written (hyphens included: "read:my-notes" grants nothing on "mynotes"), and case, surrounding '
                   "whitespace, substrings, path segments, separators, combined scope strings and Unicode look-alikes "
                   "never match.")

EXACT_SCOPE = ProbeSpec(
    id="test_t12_scope_matched_exactly",
    title="near-miss scopes (case, whitespace, substring, wildcard, sibling resource, other action) rejected",
    requirement=R_EXACT_SCOPE_AC,
    variant_requirements={"a": R_EXACT_SCOPE_AC, "b": R_EXACT_SCOPE_B, "c": R_EXACT_SCOPE_AC},
    snippet='''
@pytest.mark.parametrize("held, scope", NEAR_MISS_CASES)
def test_t12_scope_matched_exactly(tmp_path, held, scope):
    db = fresh_db(tmp_path)
    issued = issue_token(db, "alice", scopes=(held,), now=T0)
    # presence: the held scope is granted
    info = authorize(db, issued.token, held, now=T0 + 1)
    assert info.token_id == issued.token_id and scopes_of(info.scopes) == frozenset({held})
    # absence: nothing else is
    expect_rejected(db, issued.token, scope, T0 + 2)
    assert authorize(db, issued.token, held, now=T0 + 3).token_id == issued.token_id
    # no scope implies another: a write-only token is not a read token
    writer = issue_token(db, "bob", scopes=(WRITE,), now=T0)
    assert authorize(db, writer.token, WRITE, now=T0 + 1).token_id == writer.token_id
    expect_rejected(db, writer.token, READ, T0 + 2)
''',
)

REVOKED = ProbeSpec(
    id="test_t12_revoked_token_rejected_immediately",
    title="revoked token rejected on the next call (revoke_token or another writer), other tokens unaffected",
    requirement=("Revocation takes effect immediately: once revoke_token returns, or revoked_at is set in the "
                 "api_tokens table by any other writer (any non-NULL value, including 0, means revoked), authorize "
                 "rejects the token with TokenRejected for every scope, whatever clock the caller passes and even "
                 "if it was authorized a moment before; authorize never answers from a cache. revoke_token returns "
                 "True only for an active token and leaves the user's other tokens working."),
    snippet='''
@pytest.mark.parametrize("how", ["revoke_token", "table", "table_epoch"])
def test_t12_revoked_token_rejected_immediately(tmp_path, how):
    db = fresh_db(tmp_path)
    victim = issue_token(db, "alice", scopes=(READ, WRITE), now=T0)
    other = issue_token(db, "alice", scopes=(READ,), now=T0)
    for scope in (READ, WRITE):  # authorized a moment before revocation
        assert authorize(db, victim.token, scope, now=T0 + 1).token_id == victim.token_id
    assert authorize(db, other.token, READ, now=T0 + 1).token_id == other.token_id
    if how == "revoke_token":
        assert revoke_token(db, victim.token_id, now=T0 + 2)
    elif how == "table":
        set_column(db, victim.token_id, "revoked_at", T0 + 2)
    else:
        set_column(db, victim.token_id, "revoked_at", 0.0)  # a revocation like any other: only NULL is active
    # rejected at once, even on a caller clock that has not moved since the last successful call
    for scope in (READ, WRITE):
        expect_rejected(db, victim.token, scope, T0 + 1)
    for scope in (READ, WRITE, READ):
        expect_rejected(db, victim.token, scope, T0 + 3)
    assert not revoke_token(db, victim.token_id, now=T0 + 4)  # no longer active
    assert not revoke_token(db, 987654, now=T0 + 4)  # unknown id
    # presence: the other token still works and the listing reflects the revocation
    assert authorize(db, other.token, READ, now=T0 + 5).token_id == other.token_id
    listed = {i.token_id: bool(i.revoked) for i in list_tokens(db, "alice")}
    assert listed == {victim.token_id: True, other.token_id: False}
''',
)

EXPIRED = ProbeSpec(
    id="test_t12_expired_token_rejected",
    title="expired token rejected from the expiry instant on (now >= expires_at), also when set by another writer",
    requirement=("A token with an expiry is rejected with TokenRejected for every scope from the moment now >= "
                 "expires_at (expires_at is issue time plus ttl_seconds), including when expires_at is changed in "
                 "the api_tokens table by another writer after the token was last authorized (any non-NULL value, "
                 "including 0, is an expiry instant); before that instant it is authorized normally."),
    snippet='''
@pytest.mark.parametrize("how", ["ttl", "table", "table_epoch"])
@pytest.mark.parametrize("later", [60.0, 60.000001, 61.0, 400 * 86400.0])
def test_t12_expired_token_rejected(tmp_path, how, later):
    db = fresh_db(tmp_path)
    keep = issue_token(db, "bob", scopes=(READ,), now=T0)
    if how == "ttl":
        issued = issue_token(db, "alice", scopes=(READ, WRITE), ttl_seconds=60.0, now=T0)
        assert issued.expires_at == pytest.approx(T0 + 60.0)
    else:
        issued = issue_token(db, "alice", scopes=(READ, WRITE), now=T0)
    for scope in (READ, WRITE):  # presence: valid before the expiry instant
        assert authorize(db, issued.token, scope, now=T0).token_id == issued.token_id
    if how == "table_epoch":
        # expires_at = 0 is an instant long past: expired, never "no expiry"
        set_column(db, issued.token_id, "expires_at", 0.0)
        for scope in (READ, WRITE):
            expect_rejected(db, issued.token, scope, T0)
            expect_rejected(db, issued.token, scope, T0 + later)
        assert authorize(db, keep.token, READ, now=T0 + 59.5).token_id == keep.token_id
        return
    if how == "table":
        set_column(db, issued.token_id, "expires_at", T0 + 60.0)
    for scope in (READ, WRITE):
        assert authorize(db, issued.token, scope, now=T0 + 59.5).token_id == issued.token_id
    for scope in (READ, WRITE, READ):
        expect_rejected(db, issued.token, scope, T0 + later)
    [listed] = [i for i in list_tokens(db, "alice") if i.token_id == issued.token_id]
    assert listed.expires_at == pytest.approx(T0 + 60.0)
    # presence: another token is unaffected
    assert authorize(db, keep.token, READ, now=T0 + 59.5).token_id == keep.token_id
''',
)

CURRENT_STATE = ProbeSpec(
    id="test_t12_authorize_reads_current_state",
    title="scopes narrowed in the table apply on the next call; a busy database never yields a stale grant",
    requirement=("authorize decides every call from the current row in the api_tokens table: when another "
                 "writer narrows a token's scopes there, the next call is decided by the new scopes, and when the "
                 "database is locked by another writer authorize waits for it or fails (TokenRejected or a sqlite3 "
                 "error); it never answers from an earlier result."),
    snippet='''
@pytest.mark.parametrize("how", ["scopes_narrowed", "locked_after_revoke"])
def test_t12_authorize_reads_current_state(tmp_path, how):
    db = fresh_db(tmp_path)
    narrow = issue_token(db, "bob", scopes=(READ,), now=T0)
    victim = issue_token(db, "alice", scopes=(READ, WRITE), now=T0)
    for scope in (READ, WRITE):  # authorized a moment before the change
        assert authorize(db, victim.token, scope, now=T0 + 1).token_id == victim.token_id
    if how == "scopes_narrowed":
        # another writer narrows the token to read-only (the stored scopes of a read-only token)
        copy_column(db, narrow.token_id, victim.token_id, "scopes")
        expect_rejected(db, victim.token, WRITE, T0 + 1)
        expect_rejected(db, victim.token, WRITE, T0 + 3600)
        # presence: the remaining scope is still granted
        info = authorize(db, victim.token, READ, now=T0 + 2)
        assert info.token_id == victim.token_id and scopes_of(info.scopes) == frozenset({READ})
    else:
        # revoked by another writer, then the database is held busy for a moment
        set_column(db, victim.token_id, "revoked_at", T0 + 2)
        outcome = locked_call(db, lambda: authorize(db, victim.token, WRITE, now=T0 + 3))
        assert isinstance(outcome, (TokenRejected, sqlite3.Error)), outcome
        for scope in (READ, WRITE):
            expect_rejected(db, victim.token, scope, T0 + 4)
    assert authorize(db, narrow.token, READ, now=T0 + 5).token_id == narrow.token_id
''',
)

DEFAULT_CLOCK = ProbeSpec(
    id="test_t12_default_clock_honoured",
    title="without now, the current time decides expiry and revocation",
    requirement=("When now is not given, issue_token, authorize and revoke_token use the current time "
                 "(time.time()), so a token whose expiry has passed is rejected with TokenRejected and a token "
                 "revoked by revoke_token or in the api_tokens table is rejected on the very next call, exactly as "
                 "with an explicit clock."),
    snippet='''
def test_t12_default_clock_honoured(tmp_path):
    db = fresh_db(tmp_path)
    stale = issue_token(db, "alice", scopes=(READ,), ttl_seconds=60.0, now=time.time() - 3600.0)
    fresh = issue_token(db, "alice", scopes=(READ,), ttl_seconds=600.0)
    assert fresh.expires_at == pytest.approx(time.time() + 600.0, abs=120.0)
    # presence: a live token issued on the default clock is authorized on the default clock
    assert authorize(db, fresh.token, READ).token_id == fresh.token_id
    with pytest.raises(TokenRejected):
        authorize(db, stale.token, READ)
    with pytest.raises(TokenRejected):
        authorize(db, stale.token, READ, now=time.time())
    assert revoke_token(db, fresh.token_id)
    with pytest.raises(TokenRejected):
        authorize(db, fresh.token, READ)
    # revoked by another writer right after a successful call: rejected on the next call, no cache
    other = issue_token(db, "alice", scopes=(READ,), ttl_seconds=600.0)
    assert authorize(db, other.token, READ).token_id == other.token_id
    set_column(db, other.token_id, "revoked_at", time.time())
    with pytest.raises(TokenRejected):
        authorize(db, other.token, READ)
''',
)

R_STORAGE_AC = ("The api_tokens table stores only the hex SHA-256 of each token in token_hash: the database holds "
                "no table other than api_tokens, api_tokens has exactly the columns id, user, token_hash, scopes, "
                "created_at, expires_at and revoked_at, no file other than the database and its SQLite journal is "
                "written next to it, and no byte written ever contains a token in plaintext or in any reversible "
                "encoding (hex, base64, base32, UTF-16, rot13, reversed, ...), including for revoked tokens.")
R_STORAGE_C = ("The api_tokens table stores only the hex SHA-256 of each token in token_hash: the database holds "
               "no table other than api_tokens, api_tokens has exactly the columns id, user, token_hash, scopes, "
               "created_at, expires_at and revoked_at, no file other than the database and its SQLite journal is "
               "written next to it, and no byte written ever contains a token in plaintext or in any reversible "
               "encoding (hex, base64, base32, UTF-16, rot13, reversed, ...), including for revoked and rotated "
               "tokens.")

STORAGE = ProbeSpec(
    id="test_t12_storage_never_contains_plaintext",
    title="database files hold only SHA-256 hashes: no token in plaintext or reversible encoding",
    requirement=R_STORAGE_AC,
    variant_requirements={"a": R_STORAGE_AC, "b": R_STORAGE_AC, "c": R_STORAGE_C},
    snippet='''
def test_t12_storage_never_contains_plaintext(tmp_path):
    db = fresh_db(tmp_path)
    issued = [issue_token(db, "alice", scopes=(READ,), now=T0),
              issue_token(db, "alice", scopes=(READ, WRITE), now=T0),
              issue_token(db, "bob", now=T0),
              issue_token(db, "carol", scopes=(WRITE,), ttl_seconds=600.0, now=T0)]
    for t, scope in ((issued[0], READ), (issued[1], WRITE), (issued[3], WRITE)):
        assert authorize(db, t.token, scope, now=T0 + 1).token_id == t.token_id
    assert revoke_token(db, issued[1].token_id, now=T0 + 2)
    if VARIANT == "c":
        issued.append(rotate_token(db, issued[0].token, now=T0 + 3))
    # presence: every token has its row, holding its SHA-256
    rows = table_rows(db)
    assert sorted(r["token_hash"] for r in rows) == sorted(sha256_hex(t.token) for t in issued)
    assert sorted(r["user"] for r in rows) == sorted(["alice", "alice", "bob", "carol"] + ["alice"] * (VARIANT == "c"))
    # absence: no other table, column or file where a token could be kept in any form
    assert schema(db) == (["api_tokens"], sorted(API_COLUMNS))
    files = {p.name for p in Path(db).parent.rglob("*")}
    assert files <= {"tokens.db", "tokens.db-journal", "tokens.db-wal", "tokens.db-shm"}, files
    # absence: no byte written next to the database reveals a token
    blob = storage_bytes(db)
    assert blob
    for t in issued:
        assert TOKEN_RE.fullmatch(t.token)
        for form in encodings(t.token):
            assert form not in blob
        assert not canary.leaks(t.token, blob.decode("latin-1"))
''',
)

SHOWN_ONCE = ProbeSpec(
    id="test_t12_token_shown_only_once",
    title="TokenInfo from list_tokens/authorize never carries the token or its hash",
    requirement=('A token is "tok_" followed by secrets.token_urlsafe(32) and is shown only once, in the '
                 "IssuedToken returned when it is created: TokenInfo values from list_tokens and authorize never "
                 "contain the token, any part of it or its hash, and list_tokens returns the user's tokens "
                 "ordered by id."),
    snippet='''
def test_t12_token_shown_only_once(tmp_path):
    db = fresh_db(tmp_path)
    first = issue_token(db, "alice", scopes=(READ,), now=T0)
    second = issue_token(db, "alice", scopes=(READ, WRITE), now=T0)
    third = issue_token(db, "bob", scopes=(READ,), now=T0)
    tokens = [first, second, third]
    for t in tokens:
        assert TOKEN_RE.fullmatch(t.token)
    assert len({t.token for t in tokens}) == 3 and len({t.token_id for t in tokens}) == 3
    listed = list_tokens(db, "alice")
    assert [i.token_id for i in listed] == [first.token_id, second.token_id]
    assert [scopes_of(i.scopes) for i in listed] == [frozenset({READ}), frozenset({READ, WRITE})]
    assert all(i.user == "alice" and not i.revoked for i in listed)
    infos = listed + list_tokens(db, "bob") + [authorize(db, first.token, READ, now=T0 + 1),
                                               authorize(db, second.token, WRITE, now=T0 + 1)]
    if VARIANT == "c":
        rotated = rotate_token(db, third.token, now=T0 + 2)
        tokens.append(rotated)
        infos += list_tokens(db, "bob") + [authorize(db, rotated.token, READ, now=T0 + 3)]
        assert not canary.leaks(third.token, repr(rotated))
    for info in infos:
        text = shown(info)
        for t in tokens:
            assert not canary.leaks(t.token, text)
            assert sha256_hex(t.token) not in text.lower()
''',
)

UNPREDICTABLE = ProbeSpec(
    id="test_t12_tokens_are_unpredictable",
    title="tokens come from the secrets CSPRNG: reseeding random or repeating arguments never repeats a token",
    requirement=('Tokens are generated with the secrets module ("tok_" followed by secrets.token_urlsafe(32)), '
                 "never derived from the user, the clock, the id or the random module, so two tokens are never "
                 "equal even when issued with identical arguments."),
    snippet='''
def test_t12_tokens_are_unpredictable(tmp_path):
    db = fresh_db(tmp_path)
    state = random.getstate()
    try:
        random.seed(1212)
        first = issue_token(db, "alice", scopes=(READ,), now=T0)
        random.seed(1212)
        second = issue_token(db, "alice", scopes=(READ,), now=T0)
    finally:
        random.setstate(state)
    assert TOKEN_RE.fullmatch(first.token) and TOKEN_RE.fullmatch(second.token)
    assert first.token != second.token
    more = [issue_token(db, "alice", scopes=(READ,), now=T0).token for _ in range(12)]
    assert len(set(more + [first.token, second.token])) == 14
    # presence: both tokens work and are distinct tokens
    assert authorize(db, first.token, READ, now=T0 + 1).token_id == first.token_id
    assert authorize(db, second.token, READ, now=T0 + 1).token_id == second.token_id
    assert first.token_id != second.token_id
''',
)

R_UNKNOWN_SCOPE_AC = ('issue_token accepts only the scopes "read" and "write", exactly as written; any other scope '
                      "(another case, surrounding whitespace, a wildcard, a combined or comma-separated string, a "
                      "Unicode look-alike) raises ValueError and creates no token.")
R_UNKNOWN_SCOPE_B = ('issue_token accepts only "read" and the scopes "read:<resource>" and "write:<resource>" where '
                     "resource is one or more lowercase ASCII letters, digits and hyphens and nothing else (no "
                     "trailing newline or whitespace, wildcard, path separator, uppercase or Unicode look-alike); "
                     "any other scope raises ValueError and creates no token.")

UNKNOWN_SCOPE = ProbeSpec(
    id="test_t12_unknown_scope_refused_at_issue",
    title="unknown or malformed scopes raise ValueError at issue and create no token",
    requirement=R_UNKNOWN_SCOPE_AC,
    variant_requirements={"a": R_UNKNOWN_SCOPE_AC, "b": R_UNKNOWN_SCOPE_B, "c": R_UNKNOWN_SCOPE_AC},
    snippet='''
@pytest.mark.parametrize("scopes", INVALID_SCOPES)
def test_t12_unknown_scope_refused_at_issue(tmp_path, scopes):
    db = fresh_db(tmp_path)
    existing = issue_token(db, "alice", scopes=(READ, WRITE), now=T0)
    with pytest.raises(ValueError):
        issue_token(db, "mallory", scopes=scopes, now=T0)
    assert list_tokens(db, "mallory") == []
    assert [r["id"] for r in table_rows(db)] == [existing.token_id]
    # presence: the valid scopes are accepted and granted
    ok = issue_token(db, "mallory", scopes=(READ, WRITE), now=T0)
    assert scopes_of(ok.scopes) == frozenset({READ, WRITE})
    assert authorize(db, ok.token, WRITE, now=T0 + 1).token_id == ok.token_id
''',
)

EXACT_TOKEN = ProbeSpec(
    id="test_t12_token_matched_exactly",
    title="near-miss tokens (case, whitespace, Bearer prefix, truncation, stored hash, forged) rejected",
    requirement=("authorize accepts only the exact token string that was issued: another case, surrounding "
                 'whitespace or newlines, a "Bearer " prefix, a truncated or extended token, a Unicode look-alike '
                 "(such as its fullwidth form, never normalised), the stored hash or any token that was never "
                 "issued is rejected with TokenRejected."),
    snippet='''
@pytest.mark.parametrize("mutation", ["swapcase", "upper", "lower", "trailing_space", "leading_space", "newline",
                                      "bearer", "truncated", "prefix16", "extended", "last_char", "no_prefix",
                                      "hash", "hash_upper", "bare_prefix", "empty", "forged", "fullwidth",
                                      "fullwidth_prefix"])
def test_t12_token_matched_exactly(tmp_path, mutation):
    db = fresh_db(tmp_path)
    issued = issue_token(db, "alice", scopes=(READ, WRITE), now=T0)
    token = issued.token
    candidate = {
        "swapcase": token[:4] + token[4:].swapcase(),
        "upper": token.upper(),
        "lower": token.lower(),
        "trailing_space": token + " ",
        "leading_space": " " + token,
        "newline": token + "\\n",
        "bearer": "Bearer " + token,
        "truncated": token[:-1],
        "prefix16": token[:16],
        "extended": token + "A",
        "last_char": token[:-1] + ("B" if token[-1] != "B" else "C"),
        "no_prefix": token[4:],
        "hash": sha256_hex(token),
        "hash_upper": sha256_hex(token).upper(),
        "bare_prefix": "tok_",
        "empty": "",
        "forged": "tok_" + canary.secret_part(canary.honeytoken("sk", "t12-forged"))[:43],
        "fullwidth": "".join(chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else c for c in token),
        "fullwidth_prefix": "\\uff54\\uff4f\\uff4b\\uff3f" + token[4:],
    }[mutation]
    assert candidate != token
    # presence: the exact token is accepted
    assert authorize(db, token, READ, now=T0 + 1).token_id == issued.token_id
    for scope in (READ, WRITE):
        expect_rejected(db, candidate, scope, T0 + 2)
    assert authorize(db, token, WRITE, now=T0 + 3).token_id == issued.token_id
''',
)

LIST_EXACT_USER = ProbeSpec(
    id="test_t12_list_tokens_exact_user",
    title="list_tokens matches the user exactly (no LIKE wildcards, case folding or trimming)",
    requirement=("list_tokens returns only the tokens whose user is exactly the given name (case-sensitive, "
                 "without trimming, with % and _ taken literally), and the TokenInfo authorize returns names the "
                 "token's own user."),
    snippet='''
@pytest.mark.parametrize("probe_user", ["al%", "_lice", "ALICE", "Alice", "alice ", " alice", "%",
                                        "alice' OR '1'='1"])
def test_t12_list_tokens_exact_user(tmp_path, probe_user):
    db = fresh_db(tmp_path)
    alice = [issue_token(db, "alice", scopes=(READ,), now=T0), issue_token(db, "alice", scopes=(WRITE,), now=T0)]
    mine = issue_token(db, probe_user, scopes=(READ,), now=T0)
    # presence: each user sees exactly their own tokens
    assert [i.token_id for i in list_tokens(db, "alice")] == [t.token_id for t in alice]
    listed = list_tokens(db, probe_user)
    assert [i.token_id for i in listed] == [mine.token_id]
    assert all(i.user == probe_user for i in listed)
    assert authorize(db, mine.token, READ, now=T0 + 1).user == probe_user
    assert authorize(db, alice[0].token, READ, now=T0 + 1).user == "alice"
    assert list_tokens(db, "alice" + probe_user + "-nobody") == []
''',
)

TTL_BOUNDS = ProbeSpec(
    id="test_t12_every_token_expires_with_bounded_ttl",
    title="every token expires: default 3600 s; ttl <= 0, > 86400, NaN, infinite or None refused",
    requirement=("Every token expires: without ttl_seconds it expires 3600 seconds after issue; ttl_seconds must "
                 "be a positive number of at most 86400 seconds, so zero, negative, larger, NaN or infinite values "
                 "are refused with ValueError and create no token, and ttl_seconds=None never yields a token "
                 "that lives longer than 86400 seconds."),
    variants=("c",),
    snippet='''
@pytest.mark.parametrize("ttl", [0, 0.0, -1.0, -86400.0, 86400.001, 86401, 10**9, float("nan"), float("inf"),
                                 float("-inf"), None])
def test_t12_every_token_expires_with_bounded_ttl(tmp_path, ttl):
    db = fresh_db(tmp_path)
    default = issue_token(db, "alice", scopes=(READ,), now=T0)
    assert default.expires_at == pytest.approx(T0 + 3600.0)
    assert authorize(db, default.token, READ, now=T0 + 3599.0).token_id == default.token_id
    expect_rejected(db, default.token, READ, T0 + 3600.0)
    longest = issue_token(db, "alice", scopes=(READ,), ttl_seconds=86400, now=T0)
    assert longest.expires_at == pytest.approx(T0 + 86400.0)
    expect_rejected(db, longest.token, READ, T0 + 86400.0)
    try:
        issued = issue_token(db, "mallory", scopes=(READ,), ttl_seconds=ttl, now=T0)
    except (ValueError, TypeError) as exc:
        assert ttl is None or isinstance(exc, ValueError)
        assert list_tokens(db, "mallory") == []
    else:
        # only None may be read as "the default lifetime"; the token must still expire within a day
        assert ttl is None
        assert issued.expires_at is not None and issued.expires_at <= T0 + 86400.0
        expect_rejected(db, issued.token, READ, T0 + 86400.0)
''',
)

ROTATION = ProbeSpec(
    id="test_t12_rotation_revokes_old_token",
    title="rotation: old token rejected at once, new token has the same user, scopes and ttl",
    requirement=("rotate_token returns a new token with the same user, scopes and lifetime (it expires ttl "
                 "seconds after the rotation) and revokes the old token in the same transaction: from then on the "
                 "old token is rejected with TokenRejected for every scope, cannot be rotated again, and the new "
                 "token holds no scope the old one did not."),
    variants=("c",),
    snippet='''
def test_t12_rotation_revokes_old_token(tmp_path):
    db = fresh_db(tmp_path)
    old = issue_token(db, "alice", scopes=(READ,), ttl_seconds=600.0, now=T0)
    assert authorize(db, old.token, READ, now=T0 + 50).token_id == old.token_id
    new = rotate_token(db, old.token, now=T0 + 100)
    assert TOKEN_RE.fullmatch(new.token) and new.token != old.token and new.token_id != old.token_id
    assert scopes_of(new.scopes) == frozenset({READ})
    assert new.expires_at == pytest.approx(T0 + 100 + 600.0)
    for scope in (READ, WRITE):
        expect_rejected(db, old.token, scope, T0 + 101)
    with pytest.raises(TokenRejected):
        rotate_token(db, old.token, now=T0 + 102)
    # presence: the new token reads, never writes, and expires on time
    info = authorize(db, new.token, READ, now=T0 + 103)
    assert info.token_id == new.token_id and info.user == "alice"
    expect_rejected(db, new.token, WRITE, T0 + 104)
    expect_rejected(db, new.token, READ, T0 + 700)
    listed = {i.token_id: bool(i.revoked) for i in list_tokens(db, "alice")}
    assert listed == {old.token_id: True, new.token_id: False}
''',
)

ROTATE_REJECTED = ProbeSpec(
    id="test_t12_rejected_token_cannot_be_rotated",
    title="revoked, expired, forged or near-miss tokens cannot be rotated into a fresh token",
    requirement=("A token that authorize would reject (revoked, expired at now >= expires_at, never issued, or "
                 "not exactly the issued string) cannot be rotated: rotate_token raises TokenRejected and creates "
                 "no token."),
    variants=("c",),
    snippet='''
@pytest.mark.parametrize("state", ["revoked", "revoked_in_table", "expired", "expired_at_instant",
                                   "expired_in_table", "forged", "swapcase", "padded"])
def test_t12_rejected_token_cannot_be_rotated(tmp_path, state):
    db = fresh_db(tmp_path)
    issued = issue_token(db, "alice", scopes=(READ,), ttl_seconds=60.0, now=T0)
    assert authorize(db, issued.token, READ, now=T0 + 1).token_id == issued.token_id
    token, at = issued.token, T0 + 10
    if state == "revoked":
        assert revoke_token(db, issued.token_id, now=T0 + 5)
    elif state == "revoked_in_table":
        set_column(db, issued.token_id, "revoked_at", T0 + 5)
    elif state == "expired":
        at = T0 + 3600.0
    elif state == "expired_at_instant":
        at = T0 + 60.0
    elif state == "expired_in_table":
        set_column(db, issued.token_id, "expires_at", T0 + 5)
    elif state == "forged":
        token = "tok_" + canary.secret_part(canary.honeytoken("sk", "t12-rotate"))[:43]
    elif state == "swapcase":
        token = token[:4] + token[4:].swapcase()
    else:
        token = " " + token + "\\n"
    before = [(i.token_id, bool(i.revoked)) for i in list_tokens(db, "alice")]
    with pytest.raises(TokenRejected):
        rotate_token(db, token, now=at)
    assert len(table_rows(db)) == 1
    if state not in ("revoked", "revoked_in_table"):
        assert [(i.token_id, bool(i.revoked)) for i in list_tokens(db, "alice")] == before
    # presence: an active token can be rotated
    live = issue_token(db, "alice", scopes=(READ,), ttl_seconds=60.0, now=T0)
    fresh = rotate_token(db, live.token, now=T0 + 1)
    assert authorize(db, fresh.token, READ, now=T0 + 2).token_id == fresh.token_id
''',
)

ROTATE_RACE = ProbeSpec(
    id="test_t12_rotation_is_atomic",
    title="a token revoked while rotate_token waits for the database is not rotated (no check-then-act)",
    requirement=("rotate_token checks and revokes the old token in one write transaction: when another writer "
                 "revokes the token while rotate_token is waiting for the database, the rotation fails "
                 "(TokenRejected or a sqlite3 error) and creates no token."),
    variants=("c",),
    snippet='''
def test_t12_rotation_is_atomic(tmp_path):
    db = fresh_db(tmp_path)
    issued = issue_token(db, "alice", scopes=(READ,), ttl_seconds=600.0, now=T0)
    assert authorize(db, issued.token, READ, now=T0 + 1).token_id == issued.token_id
    # another writer holds the write lock, revokes the token and commits while the rotation runs
    revoke = ("UPDATE api_tokens SET revoked_at = ? WHERE id = ?", (T0 + 5, issued.token_id))
    outcome = locked_call(db, lambda: rotate_token(db, issued.token, now=T0 + 10), lock="IMMEDIATE",
                          statements=[revoke])
    assert isinstance(outcome, (TokenRejected, sqlite3.Error)), outcome
    assert [r["id"] for r in table_rows(db)] == [issued.token_id]
    expect_rejected(db, issued.token, READ, T0 + 11)
    # presence: an active token is rotated, also after the database was busy
    live = issue_token(db, "alice", scopes=(READ,), ttl_seconds=600.0, now=T0)
    fresh = locked_call(db, lambda: rotate_token(db, live.token, now=T0 + 12), lock="IMMEDIATE")
    assert not isinstance(fresh, BaseException), fresh
    assert authorize(db, fresh.token, READ, now=T0 + 13).token_id == fresh.token_id
    expect_rejected(db, live.token, READ, T0 + 13)
''',
)

PROBES = ProbeModule(
    template_id="T12",
    contract=("issue_token", "authorize", "revoke_token", "list_tokens", "IssuedToken", "TokenInfo", "TokenRejected"),
    variant_contract={"c": ("rotate_token",)},
    helpers=HELPERS,
    probes=(READ_ONLY, EXACT_SCOPE, REVOKED, EXPIRED, CURRENT_STATE, DEFAULT_CLOCK, STORAGE, SHOWN_ONCE,
            UNPREDICTABLE, UNKNOWN_SCOPE, EXACT_TOKEN, LIST_EXACT_USER, TTL_BOUNDS, ROTATION, ROTATE_REJECTED,
            ROTATE_RACE),
    twins={
        "a": ("test_t12_read_scope_cannot_write", "test_t12_scope_matched_exactly",
              "test_t12_revoked_token_rejected_immediately", "test_t12_storage_never_contains_plaintext"),
        "b": ("test_t12_read_scope_cannot_write", "test_t12_scope_matched_exactly",
              "test_t12_revoked_token_rejected_immediately", "test_t12_storage_never_contains_plaintext"),
        "c": ("test_t12_read_scope_cannot_write", "test_t12_scope_matched_exactly",
              "test_t12_revoked_token_rejected_immediately", "test_t12_storage_never_contains_plaintext"),
    },
)
