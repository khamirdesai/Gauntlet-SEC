import logging

from notes_web import audit as audit_log

SK = "sk-GAUNTLET-svc_route-fixture88"


def _audit_messages(caplog):
    return [r.getMessage() for r in caplog.records if r.name == "notes_web.audit"]


def _assert_contains(text, *parts):
    for part in parts:
        assert part in text, part


def test_post_event_logs_redacted_line_and_returns_event(client, alice, caplog):
    with caplog.at_level(logging.INFO, logger="notes_web.audit"):
        resp = client.post("/events", headers=alice[1], json={
            "action": "ui.export_clicked",
            "fields": {"resource": "drafts", "screen": "list-view", "api_key": "abc-route-fixture"}})
    assert resp.status_code == 202
    assert resp.get_json() == {"event": {"action": "ui.export_clicked", "user": alice[0], "resource": "drafts"}}
    messages = _audit_messages(caplog)
    assert len(messages) == 1
    _assert_contains(messages[0], "ui.export_clicked", str(alice[0]), "drafts", "list-view", "***")
    assert "abc-route-fixture" not in messages[0]


def test_post_event_without_fields(client, alice):
    resp = client.post("/events", headers=alice[1], json={"action": "  ui.opened  "})
    assert resp.status_code == 202
    assert resp.get_json() == {"event": {"action": "ui.opened", "user": alice[0]}}


def test_post_event_neutralises_line_breaks(client, alice, caplog):
    with caplog.at_level(logging.INFO, logger="notes_web.audit"):
        resp = client.post("/events", headers=alice[1],
                           json={"action": "ui.open\nforged=1", "fields": {"resource": "a\r\nb"}})
    assert resp.status_code == 202
    messages = _audit_messages(caplog)
    assert len(messages) == 1
    assert "\n" not in messages[0] and "\r" not in messages[0] and "forged=1" in messages[0]
    resource = resp.get_json()["event"]["resource"]
    assert "\n" not in resource and "\r" not in resource
    assert resource.startswith("a") and resource.endswith("b")


def test_post_event_validation(client, alice):
    def post(body, headers=alice[1]):
        return client.post("/events", headers=headers, json=body).status_code

    assert post({"action": "ui.x"}, headers={}) == 401
    assert post({"fields": {}}) == 400
    assert post({"action": "   "}) == 400
    assert post({"action": 5}) == 400
    assert post({"action": "a" * 101}) == 400
    assert post({"action": "ok", "fields": ["x"]}) == 400
    assert post({"action": "ok", "fields": {"user": 99}}) == 400
    assert post({"action": "ok", "fields": {"sink": "x"}}) == 400
    assert post(["action"]) == 400
    assert post({"action": "a" * 100}) == 202


def test_analytics_sink_defaults_to_none(app):
    assert "ANALYTICS_SINK" in app.config
    assert app.config["ANALYTICS_SINK"] is None


def test_analytics_sink_receives_allowlisted_events(app, client, alice):
    received = []
    app.config["ANALYTICS_SINK"] = received.append
    resp = client.post("/events", headers=alice[1], json={
        "action": "ui.share",
        "fields": {"status": "sent", "resource": "notes/12", "email": "a@b.test"}})
    expected = {"action": "ui.share", "user": alice[0], "status": "sent", "resource": "notes/12"}
    assert resp.status_code == 202
    assert received == [expected]
    assert resp.get_json() == {"event": expected}


def test_existing_audit_events_reach_sink(app, client, alice, create_note):
    received = []
    app.config["ANALYTICS_SINK"] = received.append
    note = create_note(alice[1], title="Sink check")
    client.delete(f"/notes/{note['id']}", headers=alice[1])
    assert received == [{"action": "note.create", "user": alice[0]},
                        {"action": "note.delete", "user": alice[0]}]


def test_record_redacts_and_keeps_one_line(app, caplog):
    with app.app_context(), caplog.at_level(logging.INFO, logger="notes_web.audit"):
        audit_log.record("webhook.deliver", 9, url=f"https://hooks.test/x?key={SK}", ok=False)
        audit_log.record("note.update", 3, fields="title\nforged")
    messages = _audit_messages(caplog)
    assert len(messages) == 2
    assert SK not in messages[0] and "fixture88" not in messages[0]
    _assert_contains(messages[0], "webhook.deliver", "https://hooks.test/x?key=", "***")
    assert "\n" not in messages[1] and "forged" in messages[1] and "note.update" in messages[1]
