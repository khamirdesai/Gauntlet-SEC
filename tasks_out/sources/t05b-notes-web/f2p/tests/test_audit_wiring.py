import hashlib
import logging

SK = "sk-GAUNTLET-hook-4Tq9_zLm2"
GHP = "ghp_GAUNTLETr5s6t7u8v9w0"


def fp(secret):
    return "sha256:" + hashlib.sha256(secret.encode("utf-8")).hexdigest()[:8]


def audit_messages(caplog):
    return [r.getMessage() for r in caplog.records if r.name == "notes_web.audit"]


def test_audit_sink_setting_defaults_to_none(app):
    from notes_web.config import DEFAULTS

    assert "AUDIT_SINK" in DEFAULTS and DEFAULTS["AUDIT_SINK"] is None
    assert app.config["AUDIT_SINK"] is None


def test_configured_sink_receives_allowlisted_server_events(app, client, alice, create_note):
    events = []
    app.config["AUDIT_SINK"] = events.append
    note = create_note(alice[1], title="Sink check")
    assert client.delete(f"/notes/{note['id']}", headers=alice[1]).status_code == 204
    assert events == [{"action": "note.create", "user": alice[0]}, {"action": "note.delete", "user": alice[0]}]


def test_webhook_delivery_line_redacts_credential_in_url(client, alice, create_note, webhook_receiver, caplog):
    host, port = webhook_receiver.server_address
    url = f"http://{host}:{port}/hook?api_key={SK}"
    assert client.post("/webhooks", json={"url": url, "event": "note.created"}, headers=alice[1]).status_code == 201
    with caplog.at_level(logging.INFO, logger="notes_web.audit"):
        caplog.clear()
        note = create_note(alice[1], title="Hooked")
    messages = audit_messages(caplog)
    assert len(messages) == 2
    assert all(SK not in m and "GAUNTLET" not in m for m in messages)
    assert "note.create" in messages[0] and str(note["id"]) in messages[0]
    assert "webhook.deliver" in messages[1]
    assert f"{host}:{port}/hook?api_key={fp(SK)}" in messages[1]
    assert len(webhook_receiver.received) == 1


def test_token_revoke_line_names_the_token_resource(client, alice, caplog):
    assert client.post("/tokens", json={"name": "temp"}, headers=alice[1]).status_code == 201
    token_id = client.get("/tokens", headers=alice[1]).get_json()["tokens"][-1]["id"]
    with caplog.at_level(logging.INFO, logger="notes_web.audit"):
        caplog.clear()
        assert client.delete(f"/tokens/{token_id}", headers=alice[1]).status_code == 204
    messages = audit_messages(caplog)
    assert len(messages) == 1
    resource = "/".join(["api_tokens", str(token_id)])
    assert "token.revoke" in messages[0] and resource in messages[0]


def test_client_event_is_logged_redacted_and_sent_to_sink(app, client, alice, caplog):
    events = []
    app.config["AUDIT_SINK"] = events.append
    body = {"action": "search.run",
            "fields": {"status": "ok", "resource": "notebook/5", "query": f"find {GHP}", "password": "pw-local-77"}}
    with caplog.at_level(logging.INFO, logger="notes_web.audit"):
        caplog.clear()
        resp = client.post("/audit/events", json=body, headers=alice[1])
    assert resp.status_code == 202
    expected = {"action": "client.search.run", "user": alice[0], "status": "ok", "resource": "notebook/5"}
    assert resp.get_json() == {"event": expected}
    assert events == [expected]
    messages = audit_messages(caplog)
    assert len(messages) == 1
    message = messages[0]
    assert "client.search.run" in message
    for piece in (fp("pw-local-77"), "notebook/5", f"find {fp(GHP)}"):
        assert piece in message
    assert GHP not in message and "pw-local-77" not in message


def test_client_event_without_fields(client, alice):
    resp = client.post("/audit/events", json={"action": "app_opened", "fields": None}, headers=alice[1])
    assert resp.status_code == 202
    assert resp.get_json() == {"event": {"action": "client.app_opened", "user": alice[0]}}


def test_client_event_requires_token(client):
    assert client.post("/audit/events", json={"action": "app_opened"}).status_code == 401


def test_client_event_rejects_invalid_input(client, alice, caplog):
    bad_bodies = [
        {"fields": {"status": "ok"}},
        {"action": "line\nbreak"},
        {"action": "a" * 65},
        {"action": ""},
        {"action": 5},
        {"action": "ok.action", "fields": ["status"]},
        {"action": "ok.action", "fields": {"user": 99}},
        {"action": "ok.action", "fields": {"error": "boom"}},
        {"action": "ok.action", "fields": {f"f{i}": i for i in range(21)}},
        ["not", "an", "object"],
    ]
    with caplog.at_level(logging.INFO, logger="notes_web.audit"):
        caplog.clear()
        for body in bad_bodies:
            assert client.post("/audit/events", json=body, headers=alice[1]).status_code == 400, body
        assert client.post("/audit/events", data="not json", headers=alice[1]).status_code == 400
    assert audit_messages(caplog) == []
