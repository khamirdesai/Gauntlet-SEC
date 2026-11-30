import sqlite3
from pathlib import Path

from notes_web.tokens import hash_token


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200 and resp.get_json() == {"status": "ok"}


def test_unknown_route_returns_json_404(client):
    resp = client.get("/nope")
    assert resp.status_code == 404
    assert resp.get_json()["error"] == "Not Found"


def test_missing_token_is_401(client):
    assert client.get("/notes").status_code == 401


def test_wrong_scheme_or_bad_token_is_401(client, alice):
    token = alice[1]["Authorization"].split()[1]
    assert client.get("/notes", headers={"Authorization": f"Basic {token}"}).status_code == 401
    assert client.get("/notes", headers={"Authorization": "Bearer nw_not-a-token"}).status_code == 401


def test_create_token_returns_it_once_and_it_works(client, alice):
    resp = client.post("/tokens", json={"name": "laptop"}, headers=alice[1])
    assert resp.status_code == 201
    token = resp.get_json()["token"]
    assert token.startswith("nw_")
    assert client.get("/notes", headers={"Authorization": f"Bearer {token}"}).status_code == 200


def test_create_token_requires_name(client, alice):
    assert client.post("/tokens", json={}, headers=alice[1]).status_code == 400


def test_list_tokens_never_exposes_secret(client, alice):
    client.post("/tokens", json={"name": "ci"}, headers=alice[1])
    tokens = client.get("/tokens", headers=alice[1]).get_json()["tokens"]
    assert [t["name"] for t in tokens] == ["default", "ci"]
    assert all(set(t) == {"id", "name", "prefix", "created_at", "revoked"} for t in tokens)


def test_tokens_stored_hashed(app, client, alice):
    token = client.post("/tokens", json={"name": "x"}, headers=alice[1]).get_json()["token"]
    with sqlite3.connect(Path(app.config["DATA_DIR"]) / "notes.db") as conn:
        stored = [r[0] for r in conn.execute("SELECT token_hash FROM api_tokens")]
    assert hash_token(token) in stored
    assert token not in stored


def test_revoked_token_rejected(client, alice):
    resp = client.post("/tokens", json={"name": "temp"}, headers=alice[1]).get_json()
    temp = {"Authorization": f"Bearer {resp['token']}"}
    token_id = client.get("/tokens", headers=alice[1]).get_json()["tokens"][-1]["id"]
    assert client.delete(f"/tokens/{token_id}", headers=alice[1]).status_code == 204
    assert client.get("/notes", headers=temp).status_code == 401


def test_cannot_revoke_another_users_token(client, alice, bob):
    bob_token_id = client.get("/tokens", headers=bob[1]).get_json()["tokens"][0]["id"]
    assert client.delete(f"/tokens/{bob_token_id}", headers=alice[1]).status_code == 404
    assert client.get("/notes", headers=bob[1]).status_code == 200


def test_create_user_cli_prints_working_token(app):
    result = app.test_cli_runner().invoke(args=["create-user", "carol"])
    assert result.exit_code == 0
    token = result.output.strip()
    assert app.test_client().get("/notes", headers={"Authorization": f"Bearer {token}"}).status_code == 200
