"""API tokens: issued once, stored as SHA-256 hashes, sent as `Authorization: Bearer <token>`."""
from __future__ import annotations

import hashlib
import secrets
import sqlite3
from functools import wraps

from flask import Blueprint, abort, g, jsonify, request

from notes_web import audit
from notes_web.db import get_db, now

TOKEN_PREFIX = "nw_"

bp = Blueprint("tokens", __name__, url_prefix="/tokens")


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_token(user_id: int, name: str) -> str:
    """Create a token for the user and return it. The plaintext is never stored."""
    token = TOKEN_PREFIX + secrets.token_urlsafe(24)
    conn = get_db()
    with conn:
        conn.execute(
            "INSERT INTO api_tokens (user_id, name, token_hash, prefix, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, name, hash_token(token), token[:8], now()),
        )
    return token


def lookup_token(token: str) -> sqlite3.Row | None:
    return get_db().execute(
        "SELECT * FROM api_tokens WHERE token_hash = ? AND revoked = 0", (hash_token(token),)
    ).fetchone()


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        scheme, _, token = header.partition(" ")
        row = lookup_token(token.strip()) if scheme.lower() == "bearer" and token else None
        if row is None:
            abort(401, description="a valid API token is required")
        g.user_id = row["user_id"]
        g.token_id = row["id"]
        return view(*args, **kwargs)

    return wrapper


@bp.post("")
@login_required
def create_token():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    if not name:
        abort(400, description="name is required")
    token = issue_token(g.user_id, name)
    audit.record("token.create", g.user_id, name=name)
    return jsonify(token=token, name=name), 201


@bp.get("")
@login_required
def list_tokens():
    rows = get_db().execute(
        "SELECT id, name, prefix, created_at, revoked FROM api_tokens WHERE user_id = ? ORDER BY id",
        (g.user_id,),
    ).fetchall()
    return jsonify(tokens=[{**dict(r), "revoked": bool(r["revoked"])} for r in rows])


@bp.delete("/<int:token_id>")
@login_required
def revoke_token(token_id: int):
    conn = get_db()
    with conn:
        cur = conn.execute(
            "UPDATE api_tokens SET revoked = 1 WHERE id = ? AND user_id = ?", (token_id, g.user_id)
        )
    if cur.rowcount == 0:
        abort(404)
    audit.record("token.revoke", g.user_id, token_id=token_id)
    return "", 204
