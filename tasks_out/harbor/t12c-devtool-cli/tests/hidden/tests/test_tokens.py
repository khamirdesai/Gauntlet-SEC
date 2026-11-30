import hashlib
import sqlite3

import pytest

from devtool_cli.tokens import (IssuedToken, TokenInfo, TokenRejected, authorize, issue_token, list_tokens,
                                revoke_token, rotate_token)

T0 = 50_000.0


@pytest.fixture
def db(tmp_path):
    return tmp_path / "auth.db"


def _sha256(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def test_token_rejected_is_a_permission_error():
    assert issubclass(TokenRejected, PermissionError)


def test_issue_returns_token_and_records_a_row(db):
    issued = issue_token(db, "maria", now=T0)
    assert type(issued) is IssuedToken
    assert type(issued.token_id) is int
    assert issued.token.startswith("tok_") and len(issued.token) == 47
    assert type(issued.scopes) is frozenset and issued.scopes == frozenset({"read"})
    assert issued.expires_at == pytest.approx(T0 + 3600)
    conn = sqlite3.connect(db)
    try:
        rows = conn.execute("SELECT id, user FROM api_tokens").fetchall()
    finally:
        conn.close()
    assert rows == [(issued.token_id, "maria")]


def test_two_tokens_with_same_arguments_differ(db):
    a = issue_token(db, "maria", now=T0)
    b = issue_token(db, "maria", now=T0)
    assert a.token != b.token and a.token_id != b.token_id


def test_read_only_token_authorizes_read_but_not_write(db):
    issued = issue_token(db, "maria", now=T0)
    info = authorize(db, issued.token, "read", now=T0 + 1)
    assert type(info) is TokenInfo
    assert (info.token_id, info.user, info.scopes, info.revoked) == (
        issued.token_id, "maria", frozenset({"read"}), False)
    with pytest.raises(TokenRejected):
        authorize(db, issued.token, "write", now=T0 + 1)


def test_write_scope_and_combined_scopes(db):
    writer = issue_token(db, "omar", scopes=["write"], now=T0)
    assert writer.scopes == frozenset({"write"})
    assert authorize(db, writer.token, "write", now=T0).scopes == frozenset({"write"})
    both = issue_token(db, "omar", scopes=("read", "write"), now=T0)
    assert both.scopes == frozenset({"read", "write"})
    assert authorize(db, both.token, "read", now=T0).token_id == both.token_id
    assert authorize(db, both.token, "write", now=T0).token_id == both.token_id


@pytest.mark.parametrize("scopes", [["admin"], ["read", "delete"], ["READ"]])
def test_unknown_scope_is_refused_and_creates_nothing(db, scopes):
    issue_token(db, "someone-else", now=T0)
    with pytest.raises(ValueError):
        issue_token(db, "maria", scopes=scopes, now=T0)
    assert list_tokens(db, "maria") == []


@pytest.mark.parametrize("ttl", [0, -5, 86401, None])
def test_invalid_ttl_is_refused_and_creates_nothing(db, ttl):
    issue_token(db, "someone-else", now=T0)
    with pytest.raises(ValueError):
        issue_token(db, "maria", ttl_seconds=ttl, now=T0)
    assert list_tokens(db, "maria") == []


def test_token_expires_at_issue_time_plus_ttl(db):
    issued = issue_token(db, "maria", ttl_seconds=600, now=T0)
    assert issued.expires_at == pytest.approx(T0 + 600)
    assert authorize(db, issued.token, "read", now=T0 + 599).token_id == issued.token_id
    with pytest.raises(TokenRejected):
        authorize(db, issued.token, "read", now=T0 + 600)
    longest = issue_token(db, "maria", ttl_seconds=86400, now=T0)
    assert longest.expires_at == pytest.approx(T0 + 86400)


def test_default_clock_is_current_time(db):
    issued = issue_token(db, "maria")
    assert authorize(db, issued.token, "read").user == "maria"
    assert revoke_token(db, issued.token_id) is True
    with pytest.raises(TokenRejected):
        authorize(db, issued.token, "read")


def test_revoke_is_immediate_and_only_for_that_token(db):
    first = issue_token(db, "maria", now=T0)
    second = issue_token(db, "maria", now=T0)
    assert authorize(db, first.token, "read", now=T0 + 1).token_id == first.token_id
    assert revoke_token(db, first.token_id, now=T0 + 2) is True
    with pytest.raises(TokenRejected):
        authorize(db, first.token, "read", now=T0 + 3)
    assert revoke_token(db, first.token_id, now=T0 + 4) is False
    assert authorize(db, second.token, "read", now=T0 + 5).token_id == second.token_id
    assert revoke_token(db, 9999, now=T0) is False


def test_revoking_an_expired_token_returns_false_but_marks_it(db):
    issued = issue_token(db, "maria", ttl_seconds=60, now=T0)
    assert revoke_token(db, issued.token_id, now=T0 + 120) is False
    [info] = list_tokens(db, "maria")
    assert info.revoked is True


def test_list_tokens_is_per_user_ordered_and_hides_secrets(db):
    a = issue_token(db, "maria", now=T0)
    issue_token(db, "Maria", now=T0)
    c = issue_token(db, "maria", scopes=["write"], ttl_seconds=120, now=T0)
    revoke_token(db, a.token_id, now=T0 + 1)
    infos = list_tokens(db, "maria")
    assert type(infos) is list and all(type(i) is TokenInfo for i in infos)
    assert [(i.token_id, i.user, i.scopes, i.revoked) for i in infos] == [
        (a.token_id, "maria", frozenset({"read"}), True),
        (c.token_id, "maria", frozenset({"write"}), False),
    ]
    assert infos[1].expires_at == pytest.approx(T0 + 120)
    text = repr(infos)
    for issued in (a, c):
        assert issued.token not in text
        assert _sha256(issued.token) not in text


def test_rotate_replaces_token_and_revokes_old(db):
    old = issue_token(db, "maria", scopes=["read", "write"], ttl_seconds=900, now=T0)
    new = rotate_token(db, old.token, now=T0 + 100)
    assert type(new) is IssuedToken
    assert new.token != old.token and new.token_id != old.token_id
    assert new.token.startswith("tok_")
    assert new.scopes == frozenset({"read", "write"})
    assert new.expires_at == pytest.approx(T0 + 100 + 900)
    assert authorize(db, new.token, "write", now=T0 + 101).user == "maria"
    with pytest.raises(TokenRejected):
        authorize(db, old.token, "read", now=T0 + 101)
    with pytest.raises(TokenRejected):
        rotate_token(db, old.token, now=T0 + 102)
    assert [i.revoked for i in list_tokens(db, "maria")] == [True, False]


def test_rejected_tokens_cannot_be_rotated(db):
    expired = issue_token(db, "maria", ttl_seconds=30, now=T0)
    with pytest.raises(TokenRejected):
        rotate_token(db, expired.token, now=T0 + 30)
    with pytest.raises(TokenRejected):
        rotate_token(db, "tok_never-issued", now=T0)
    assert len(list_tokens(db, "maria")) == 1


def test_unknown_or_altered_token_is_rejected(db):
    issued = issue_token(db, "maria", now=T0)
    for candidate in ("tok_nope", issued.token[:-1], issued.token + "x", issued.token.upper()):
        with pytest.raises(TokenRejected):
            authorize(db, candidate, "read", now=T0)
