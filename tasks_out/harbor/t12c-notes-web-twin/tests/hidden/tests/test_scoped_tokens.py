import sqlite3
from contextlib import closing

import pytest

from notes_web.scoped_tokens import (
    IssuedToken,
    TokenInfo,
    TokenRejected,
    authorize,
    issue_token,
    list_tokens,
    revoke_token,
    rotate_token,
)

T0 = 1_800_000_000.0


@pytest.fixture
def db(tmp_path):
    return tmp_path / "integrations.sqlite3"


def test_rejection_is_a_permission_error():
    assert issubclass(TokenRejected, PermissionError)


def test_issue_returns_prefixed_token_with_default_read_scope(db):
    issued = issue_token(db, "maria", now=T0)
    assert type(issued) is IssuedToken
    assert type(issued.token_id) is int and type(issued.token) is str
    assert issued.token.startswith("tok_") and len(issued.token) == len("tok_") + 43
    assert type(issued.scopes) is frozenset and issued.scopes == frozenset({"read"})
    assert issued.expires_at == T0 + 3600


def test_default_token_is_read_only(db):
    issued = issue_token(db, "maria", now=T0)
    info = authorize(db, issued.token, "read", now=T0 + 1)
    assert type(info) is TokenInfo
    assert (info.token_id, info.user, info.scopes, info.revoked) == (issued.token_id, "maria", frozenset({"read"}), False)
    with pytest.raises(TokenRejected):
        authorize(db, issued.token, "write", now=T0 + 1)


def test_requested_scopes_are_granted(db):
    writer = issue_token(db, "maria", scopes=["write"], now=T0)
    info = authorize(db, writer.token, "write", now=T0)
    assert (info.token_id, info.scopes) == (writer.token_id, frozenset({"write"}))
    assert writer.scopes == frozenset({"write"})
    both = issue_token(db, "maria", scopes=("read", "write"), now=T0)
    assert authorize(db, both.token, "read", now=T0).token_id == both.token_id
    assert authorize(db, both.token, "write", now=T0).token_id == both.token_id


def test_unknown_token_is_rejected(db):
    issue_token(db, "maria", now=T0)
    with pytest.raises(TokenRejected):
        authorize(db, "tok_" + "A" * 43, "read", now=T0)


@pytest.mark.parametrize("kwargs", [
    {"scopes": ["admin"]},
    {"scopes": ["read", "delete"]},
    {"ttl_seconds": 0},
    {"ttl_seconds": -5},
    {"ttl_seconds": 86401},
    {"ttl_seconds": None},
])
def test_invalid_scope_or_ttl_raises_value_error_and_creates_nothing(db, kwargs):
    with pytest.raises(ValueError):
        issue_token(db, "maria", now=T0, **kwargs)
    assert list_tokens(db, "maria") == []


def test_token_expires_at_issue_time_plus_ttl(db):
    issued = issue_token(db, "maria", ttl_seconds=45, now=T0)
    assert issued.expires_at == T0 + 45
    assert authorize(db, issued.token, "read", now=T0 + 44.5).token_id == issued.token_id
    with pytest.raises(TokenRejected):
        authorize(db, issued.token, "read", now=T0 + 45)
    longest = issue_token(db, "maria", ttl_seconds=86400, now=T0)
    assert longest.expires_at == T0 + 86400


def test_issue_records_one_row_for_the_user(db):
    issued = issue_token(db, "maria", scopes=["read", "write"], now=T0)
    with closing(sqlite3.connect(db)) as conn:
        rows = conn.execute(
            "SELECT id, user, created_at, expires_at, revoked_at FROM api_tokens"
        ).fetchall()
    assert rows == [(issued.token_id, "maria", T0, T0 + 3600, None)]


def test_revoke_is_immediate_and_leaves_other_tokens_working(db):
    keep = issue_token(db, "maria", now=T0)
    drop = issue_token(db, "maria", now=T0)
    assert authorize(db, drop.token, "read", now=T0 + 10).token_id == drop.token_id
    assert revoke_token(db, drop.token_id, now=T0 + 20) is True
    with pytest.raises(TokenRejected):
        authorize(db, drop.token, "read", now=T0 + 21)
    assert revoke_token(db, drop.token_id, now=T0 + 30) is False
    assert authorize(db, keep.token, "read", now=T0 + 31).token_id == keep.token_id


def test_revoking_an_expired_token_returns_false_but_marks_it(db):
    issued = issue_token(db, "maria", ttl_seconds=60, now=T0)
    assert revoke_token(db, issued.token_id, now=T0 + 60) is False
    assert [t.revoked for t in list_tokens(db, "maria")] == [True]


def test_list_tokens_per_user_in_id_order_without_secrets(db):
    first = issue_token(db, "maria", now=T0)
    issue_token(db, "otto", scopes=["write"], now=T0)
    second = issue_token(db, "maria", scopes=["read", "write"], ttl_seconds=120, now=T0 + 5)
    revoke_token(db, first.token_id, now=T0 + 6)
    listed = list_tokens(db, "maria")
    assert type(listed) is list and all(type(t) is TokenInfo for t in listed)
    assert [(t.token_id, t.user, t.scopes, t.expires_at, t.revoked) for t in listed] == [
        (first.token_id, "maria", frozenset({"read"}), T0 + 3600, True),
        (second.token_id, "maria", frozenset({"read", "write"}), T0 + 125, False),
    ]
    assert all(first.token not in repr(t) and second.token not in repr(t) for t in listed)


def test_identical_requests_give_different_tokens(db):
    first = issue_token(db, "maria", now=T0)
    second = issue_token(db, "maria", now=T0)
    assert first.token != second.token and first.token_id != second.token_id


def test_rotate_replaces_token_with_same_scopes_and_lifetime(db):
    old = issue_token(db, "maria", scopes=["write"], ttl_seconds=600, now=T0)
    new = rotate_token(db, old.token, now=T0 + 100)
    assert type(new) is IssuedToken
    assert new.token != old.token and new.token.startswith("tok_")
    assert (new.scopes, new.expires_at) == (frozenset({"write"}), T0 + 700)
    assert authorize(db, new.token, "write", now=T0 + 101).user == "maria"
    with pytest.raises(TokenRejected):
        authorize(db, old.token, "write", now=T0 + 101)
    with pytest.raises(TokenRejected):
        rotate_token(db, old.token, now=T0 + 102)
    assert [(t.token_id, t.revoked) for t in list_tokens(db, "maria")] == [(old.token_id, True), (new.token_id, False)]


def test_rejected_tokens_cannot_be_rotated(db):
    expired = issue_token(db, "maria", ttl_seconds=30, now=T0)
    revoked = issue_token(db, "maria", now=T0)
    revoke_token(db, revoked.token_id, now=T0 + 1)
    for token in (expired.token, revoked.token, "tok_never-issued"):
        with pytest.raises(TokenRejected):
            rotate_token(db, token, now=T0 + 30)
    assert len(list_tokens(db, "maria")) == 2
