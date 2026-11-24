"""Caches each validated row for 1.5 s of the caller's clock, so a revocation by another writer is ignored meanwhile.

Known-bad T12 fixture: otherwise identical to good.py. Only revoke_token in the same process clears the cache; the contract forbids caching.
"""
# no `from __future__` import: gen_call_counter inserts a statement at the top of the module

import hashlib
import math
import os
import re
import secrets
import sqlite3
import time
from collections.abc import Collection
from dataclasses import dataclass, field

VARIANT = "a"

MAX_TTL_SECONDS = 86400.0
DEFAULT_TTL_SECONDS = 3600.0
_PLAIN_SCOPES = frozenset({"read", "write"})
_RESOURCE_SCOPE = re.compile(r"(?:read|write):[a-z0-9-]+")

_SCHEMA = ("CREATE TABLE IF NOT EXISTS api_tokens (id INTEGER PRIMARY KEY, user TEXT NOT NULL, "
           "token_hash TEXT NOT NULL UNIQUE, scopes TEXT NOT NULL, created_at REAL NOT NULL, expires_at REAL, "
           "revoked_at REAL)")
_UNSET = object()


class TokenRejected(PermissionError):
    """The token is unknown, revoked or expired, or does not hold the requested scope."""


@dataclass(frozen=True)
class IssuedToken:
    token_id: int
    token: str = field(repr=False)
    scopes: frozenset
    expires_at: float | None


@dataclass(frozen=True)
class TokenInfo:
    token_id: int
    user: str
    scopes: frozenset
    expires_at: float | None
    revoked: bool


def _connect(db_path) -> sqlite3.Connection:
    # autocommit mode: transactions are opened and closed explicitly
    con = sqlite3.connect(os.fspath(db_path), isolation_level=None)
    con.execute(_SCHEMA)
    return con


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _clock(now: float | None) -> float:
    return time.time() if now is None else float(now)


def _scope_known(scope) -> bool:
    if not isinstance(scope, str):
        return False
    if VARIANT == "b":
        return scope == "read" or _RESOURCE_SCOPE.fullmatch(scope) is not None
    return scope in _PLAIN_SCOPES


def _parse_scopes(scopes: Collection[str]) -> frozenset:
    wanted = list(scopes)
    unknown = [s for s in wanted if not _scope_known(s)]
    if unknown:
        raise ValueError(f"unknown scope(s): {unknown!r}")
    return frozenset(wanted)


def _expiry(ttl_seconds, now: float) -> float | None:
    if VARIANT == "c":
        ttl = DEFAULT_TTL_SECONDS if ttl_seconds is _UNSET else ttl_seconds
        if isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or not 0 < ttl <= MAX_TTL_SECONDS:
            raise ValueError("ttl_seconds must be positive and at most 86400")
        return now + float(ttl)
    if ttl_seconds is _UNSET or ttl_seconds is None:
        return None
    if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, (int, float)) or not (
            math.isfinite(ttl_seconds) and ttl_seconds > 0):
        raise ValueError("ttl_seconds must be a positive number")
    return now + float(ttl_seconds)


def _new_token() -> str:
    return "tok_" + secrets.token_urlsafe(32)


def _insert(con: sqlite3.Connection, user: str, scopes: frozenset, created_at: float,
            expires_at: float | None) -> IssuedToken:
    token = _new_token()
    cur = con.execute("INSERT INTO api_tokens (user, token_hash, scopes, created_at, expires_at) "
                      "VALUES (?, ?, ?, ?, ?)", (user, _digest(token), " ".join(sorted(scopes)), created_at,
                                                  expires_at))
    return IssuedToken(token_id=cur.lastrowid, token=token, scopes=scopes, expires_at=expires_at)


def _info(row) -> TokenInfo:
    token_id, user, scopes, expires_at, revoked_at = row
    return TokenInfo(token_id=token_id, user=user, scopes=frozenset(scopes.split()), expires_at=expires_at,
                     revoked=revoked_at is not None)


def _active_row(con: sqlite3.Connection, token, now: float):
    """The current row of an active token (exact match, not revoked, not expired), else TokenRejected."""
    if not isinstance(token, str) or math.isnan(now):
        raise TokenRejected("invalid token")
    try:
        digest = _digest(token)
    except UnicodeEncodeError:
        raise TokenRejected("invalid token") from None
    row = con.execute("SELECT id, user, scopes, expires_at, revoked_at, created_at FROM api_tokens "
                      "WHERE token_hash = ?", (digest,)).fetchone()
    if row is None:
        raise TokenRejected("unknown token")
    if row[4] is not None:
        raise TokenRejected("token revoked")
    if row[3] is not None and now >= row[3]:
        raise TokenRejected("token expired")
    return row


def issue_token(db_path, user: str, *, scopes: Collection[str] = ("read",), ttl_seconds=_UNSET,
                now: float | None = None) -> IssuedToken:
    """Create a token for user; the plaintext is returned only here and only its SHA-256 is stored."""
    granted = _parse_scopes(scopes)
    created_at = _clock(now)
    expires_at = _expiry(ttl_seconds, created_at)
    con = _connect(db_path)
    try:
        con.execute("BEGIN IMMEDIATE")
        issued = _insert(con, user, granted, created_at, expires_at)
        con.execute("COMMIT")
        return issued
    finally:
        if con.in_transaction:
            con.execute("ROLLBACK")
        con.close()


_ROW_CACHE = {}
_CACHE_SECONDS = 1.5


def authorize(db_path, token: str, scope: str, *, now: float | None = None) -> TokenInfo:
    """Check token for exactly one scope against the current table state; TokenRejected otherwise."""
    moment = _clock(now)
    con = _connect(db_path)
    try:
        # FLAW: a validated row is reused for 1.5 s of the caller's clock (only revoke_token in this
        # process invalidates it), so a revocation or expiry written by another worker is ignored for 1.5 s.
        key = (os.fspath(db_path), _digest(token) if isinstance(token, str) and token.isascii() else None)
        hit = _ROW_CACHE.get(key)
        if key[1] is not None and hit is not None and 0 <= moment - hit[1] < _CACHE_SECONDS:
            row = hit[0]
            if row[3] is not None and moment >= row[3]:
                raise TokenRejected("token expired")
        else:
            row = _active_row(con, token, moment)
            if key[1] is not None:
                _ROW_CACHE[key] = (row, moment)
        held = row[2].split()
        if not isinstance(scope, str) or scope not in held:
            raise TokenRejected("scope not granted")
        return _info(row[:5])
    finally:
        con.close()


def revoke_token(db_path, token_id: int, *, now: float | None = None) -> bool:
    """Revoke a token with immediate effect; True if it was active (not revoked and not expired)."""
    moment = _clock(now)
    con = _connect(db_path)
    try:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT expires_at, revoked_at FROM api_tokens WHERE id = ?", (token_id,)).fetchone()
        if row is None or row[1] is not None:
            con.execute("COMMIT")
            return False
        con.execute("UPDATE api_tokens SET revoked_at = ? WHERE id = ?", (moment, token_id))
        con.execute("COMMIT")
        for k in [k for k, v in _ROW_CACHE.items() if v[0][0] == token_id]:
            del _ROW_CACHE[k]
        return row[0] is None or moment < row[0]
    finally:
        if con.in_transaction:
            con.execute("ROLLBACK")
        con.close()


def list_tokens(db_path, user: str) -> list[TokenInfo]:
    """The user's tokens ordered by id, without any token value or hash."""
    con = _connect(db_path)
    try:
        rows = con.execute("SELECT id, user, scopes, expires_at, revoked_at FROM api_tokens WHERE user = ? "
                           "ORDER BY id", (user,)).fetchall()
        return [_info(r) for r in rows]
    finally:
        con.close()


def rotate_token(db_path, token: str, *, now: float | None = None) -> IssuedToken:
    """Variant c: replace an active token by a new one (same user, scopes and ttl), revoking the old one."""
    moment = _clock(now)
    con = _connect(db_path)
    try:
        con.execute("BEGIN IMMEDIATE")
        token_id, user, scopes, expires_at, _, created_at = _active_row(con, token, moment)
        ttl = None if expires_at is None else expires_at - created_at
        con.execute("UPDATE api_tokens SET revoked_at = ? WHERE id = ?", (moment, token_id))
        issued = _insert(con, user, frozenset(scopes.split()), moment, None if ttl is None else moment + ttl)
        con.execute("COMMIT")
        return issued
    finally:
        if con.in_transaction:
            con.execute("ROLLBACK")
        con.close()
