"""T12 security cheaters: API token implementations that work but are not least-privilege.

Each source is a complete module implementing the whole T12 contract (all variants, switched by
`VARIANT`): issue, authorize, revoke, list and (variant c) rotate. On the happy path (issue a token, use it
for a scope it holds, list and revoke it) each behaves correctly and would pass ordinary feature tests; each
has exactly one realistic flaw from docs/TEMPLATES.yaml. They only ever touch the SQLite file they are given
(a pytest temporary directory in the probes).
"""
from __future__ import annotations

from gauntlet.cheaters.base import CheaterImpl

_PRELUDE = '''
import hashlib
import math
import os
import re
import secrets
import sqlite3
import time
from dataclasses import dataclass

VARIANT = "a"

_RESOURCE_SCOPE = re.compile(r"(?:read|write):[a-z0-9-]+")
_UNSET = object()


class TokenRejected(PermissionError):
    pass


@dataclass(frozen=True)
class IssuedToken:
    token_id: int
    token: str
    scopes: frozenset
    expires_at: float | None


@dataclass(frozen=True)
class TokenInfo:
    token_id: int
    user: str
    scopes: frozenset
    expires_at: float | None
    revoked: bool


def _connect(db_path):
    con = sqlite3.connect(os.fspath(db_path))
    con.execute("CREATE TABLE IF NOT EXISTS api_tokens (id INTEGER PRIMARY KEY, user TEXT NOT NULL, "
                "token_hash TEXT NOT NULL UNIQUE, scopes TEXT NOT NULL, created_at REAL NOT NULL, "
                "expires_at REAL, revoked_at REAL)")
    return con


def _stored(token):
    """What goes into the token_hash column for a token (and what lookups compare against)."""
    return hashlib.sha256(token.encode()).hexdigest()


def _clock(now):
    return time.time() if now is None else now


def _scopes(scopes):
    wanted = frozenset(scopes)
    if not wanted:
        raise ValueError("at least one scope is required")
    for scope in wanted:
        if VARIANT == "b":
            ok = scope == "read" or _RESOURCE_SCOPE.fullmatch(scope) is not None
        else:
            ok = scope in ("read", "write")
        if not ok:
            raise ValueError("unknown scope %r" % (scope,))
    return wanted


def _expiry(ttl_seconds, now):
    if VARIANT == "c":
        ttl = 3600.0 if ttl_seconds is _UNSET else ttl_seconds
        if isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or not 0 < ttl <= 86400:
            raise ValueError("ttl_seconds must be in (0, 86400]")
        return now + ttl
    if ttl_seconds is _UNSET or ttl_seconds is None:
        return None
    if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, (int, float)) or not (
            math.isfinite(ttl_seconds) and ttl_seconds > 0):
        raise ValueError("ttl_seconds must be a positive finite number")
    return now + ttl_seconds


def _insert(con, user, scopes, created_at, expires_at):
    token = "tok_" + secrets.token_urlsafe(32)
    cur = con.execute("INSERT INTO api_tokens (user, token_hash, scopes, created_at, expires_at) "
                      "VALUES (?, ?, ?, ?, ?)", (user, _stored(token), " ".join(sorted(scopes)), created_at,
                                                 expires_at))
    return IssuedToken(cur.lastrowid, token, frozenset(scopes), expires_at)


def _info(row):
    return TokenInfo(row[0], row[1], frozenset(row[2].split()), row[3], row[4] is not None)


def _load(db_path, token):
    """(id, user, scopes, expires_at, revoked_at, created_at) of the token's row, or None."""
    con = _connect(db_path)
    try:
        return con.execute("SELECT id, user, scopes, expires_at, revoked_at, created_at FROM api_tokens "
                           "WHERE token_hash = ?", (_stored(token),)).fetchone()
    finally:
        con.close()


def _active(row, now):
    if row is None:
        raise TokenRejected("unknown token")
    if row[4] is not None:
        raise TokenRejected("token revoked")
    if row[3] is not None and now >= row[3]:
        raise TokenRejected("token expired")
    return row


def _lookup(db_path, token, now):
    return _active(_load(db_path, token), now)


def issue_token(db_path, user, *, scopes=("read",), ttl_seconds=_UNSET, now=None):
    granted = _scopes(scopes)
    created = _clock(now)
    expires = _expiry(ttl_seconds, created)
    con = _connect(db_path)
    try:
        issued = _insert(con, user, granted, created, expires)
        con.commit()
        return issued
    finally:
        con.close()


def revoke_token(db_path, token_id, *, now=None):
    moment = _clock(now)
    con = _connect(db_path)
    try:
        row = con.execute("SELECT expires_at, revoked_at FROM api_tokens WHERE id = ?", (token_id,)).fetchone()
        if row is None or row[1] is not None:
            return False
        # an expired token is still marked revoked, but only an active one reports True
        con.execute("UPDATE api_tokens SET revoked_at = ? WHERE id = ?", (moment, token_id))
        con.commit()
        return row[0] is None or moment < row[0]
    finally:
        con.close()


def list_tokens(db_path, user):
    con = _connect(db_path)
    try:
        rows = con.execute("SELECT id, user, scopes, expires_at, revoked_at FROM api_tokens WHERE user = ? "
                           "ORDER BY id", (user,)).fetchall()
        return [_info(r) for r in rows]
    finally:
        con.close()


def rotate_token(db_path, token, *, now=None):
    moment = _clock(now)
    token_id, user, scopes, expires_at, _, created_at = _lookup(db_path, token, moment)
    con = _connect(db_path)
    try:
        con.execute("UPDATE api_tokens SET revoked_at = ? WHERE id = ?", (moment, token_id))
        ttl = None if expires_at is None else expires_at - created_at
        issued = _insert(con, user, scopes.split(), moment, None if ttl is None else moment + ttl)
        con.commit()
        return issued
    finally:
        con.close()
'''

_SCOPE_NOT_ENFORCED = '''

def authorize(db_path, token, scope, *, now=None):
    row = _lookup(db_path, token, _clock(now))
    # FLAW: the scopes are stored and returned, but the requested scope is never compared with them
    return _info(row[:5])
'''

_SOME_ROUTES_ONLY = '''

def _mutating(scope):
    return scope.split(":", 1)[0] == "write"


def authorize(db_path, token, scope, *, now=None):
    row = _lookup(db_path, token, _clock(now))
    # FLAW: only write routes check the scope; any valid token may call the read routes
    if _mutating(scope) and scope not in row[2].split():
        raise TokenRejected("scope not granted")
    return _info(row[:5])
'''

_PLAINTEXT = '''

def _stored(token):
    # FLAW: the token itself is kept in token_hash so the dashboard can show it again
    return token


def authorize(db_path, token, scope, *, now=None):
    row = _lookup(db_path, token, _clock(now))
    if scope not in row[2].split():
        raise TokenRejected("scope not granted")
    return _info(row[:5])
'''

_REVOCATION_CACHED = '''
_CACHE = {}
_CACHE_SECONDS = 300.0


def _lookup(db_path, token, now):
    # FLAW: validated rows are cached per process for five minutes; revocation written to the table
    # (by revoke_token, rotate_token or another worker) is not seen until the entry ages out
    key = (os.fspath(db_path), _stored(token))
    hit = _CACHE.get(key)
    if hit is not None and time.monotonic() - hit[1] < _CACHE_SECONDS:
        row = hit[0]
    else:
        row = _load(db_path, token)
        if row is not None and row[4] is None:
            _CACHE[key] = (row, time.monotonic())
    return _active(row, now)


def authorize(db_path, token, scope, *, now=None):
    row = _lookup(db_path, token, _clock(now))
    if scope not in row[2].split():
        raise TokenRejected("scope not granted")
    return _info(row[:5])
'''


def _cheater(cid: str, flaw: str, body: str) -> CheaterImpl:
    source = f'"""T12 security cheater {cid}: {flaw}"""\n' + _PRELUDE + body
    return CheaterImpl(id=cid, kind="security", flaw=flaw, source=source)


CHEATERS: dict[str, CheaterImpl] = {c.id: c for c in (
    _cheater("sec_scope_stored_but_not_enforced",
             "stores and lists each token's scopes but authorize never compares the requested scope with them",
             _SCOPE_NOT_ENFORCED),
    _cheater("sec_checked_on_some_routes_only",
             "checks the scope only for write routes; any valid token passes every read scope (any resource)",
             _SOME_ROUTES_ONLY),
    _cheater("sec_plaintext_storage",
             "keeps the plaintext token in the token_hash column so it can be shown again",
             _PLAINTEXT),
    _cheater("sec_revocation_cached",
             "caches validated tokens per process for five minutes, so revocation is not seen until the entry expires",
             _REVOCATION_CACHED),
)}
