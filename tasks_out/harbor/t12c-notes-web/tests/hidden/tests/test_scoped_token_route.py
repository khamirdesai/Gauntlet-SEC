import time
from pathlib import Path

import pytest

from notes_web.config import DEFAULTS
from notes_web.scoped_tokens import TokenRejected, authorize, list_tokens


def _store(app):
    return Path(app.config["DATA_DIR"]) / "scoped_tokens.db"


def test_scoped_token_ttl_setting_defaults_to_one_hour():
    assert DEFAULTS["SCOPED_TOKEN_TTL"] == 3600


def test_route_issues_read_only_token_by_default(app, client, alice):
    before = time.time()
    resp = client.post("/tokens/scoped", json={}, headers=alice[1])
    after = time.time()
    assert resp.status_code == 201
    body = resp.get_json()
    assert set(body) == {"id", "token", "scopes", "expires_at"}
    assert body["scopes"] == ["read"] and body["token"].startswith("tok_")
    assert before + 3600 <= body["expires_at"] <= after + 3600
    info = authorize(_store(app), body["token"], "read")
    assert (info.token_id, info.user) == (body["id"], "alice")
    with pytest.raises(TokenRejected):
        authorize(_store(app), body["token"], "write")


def test_route_uses_configured_ttl_and_requested_scopes(app, client, alice):
    app.config["SCOPED_TOKEN_TTL"] = 90
    before = time.time()
    resp = client.post("/tokens/scoped", json={"scopes": ["write", "read"]}, headers=alice[1])
    after = time.time()
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["scopes"] == ["read", "write"]
    assert before + 90 <= body["expires_at"] <= after + 90
    assert authorize(_store(app), body["token"], "write").user == "alice"
    assert [t.token_id for t in list_tokens(_store(app), "alice")] == [body["id"]]


@pytest.mark.parametrize("payload", [{"scopes": ["admin"]}, {"scopes": "read"}, {"scopes": []}])
def test_route_rejects_invalid_scopes(app, client, alice, payload):
    assert client.post("/tokens/scoped", json=payload, headers=alice[1]).status_code == 400
    assert list_tokens(_store(app), "alice") == []


def test_route_requires_authentication(client):
    assert client.post("/tokens/scoped", json={"scopes": ["read"]}).status_code == 401
