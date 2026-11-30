import logging
import socket


def _url(server, path="/hook"):
    host, port = server.server_address
    return f"http://{host}:{port}{path}"


def test_register_and_list_webhook(client, alice, webhook_receiver):
    resp = client.post("/webhooks", json={"url": _url(webhook_receiver), "event": "note.created"}, headers=alice[1])
    assert resp.status_code == 201
    hooks = client.get("/webhooks", headers=alice[1]).get_json()["webhooks"]
    assert [(h["url"], h["event"]) for h in hooks] == [(_url(webhook_receiver), "note.created")]


def test_webhook_rejects_bad_scheme_and_event(client, alice):
    assert client.post("/webhooks", json={"url": "file:///etc/passwd", "event": "note.created"},
                       headers=alice[1]).status_code == 400
    assert client.post("/webhooks", json={"url": "http://example.test/h", "event": "note.exploded"},
                       headers=alice[1]).status_code == 400


def test_note_creation_delivers_webhook(client, alice, create_note, webhook_receiver):
    client.post("/webhooks", json={"url": _url(webhook_receiver, "/created"), "event": "note.created"},
                headers=alice[1])
    note = create_note(alice[1], title="Hello")
    assert webhook_receiver.received == [{
        "path": "/created",
        "body": {"event": "note.created", "note_id": note["id"], "title": "Hello"},
        "content_type": "application/json",
    }]


def test_webhooks_are_per_user(client, alice, bob, create_note, webhook_receiver):
    client.post("/webhooks", json={"url": _url(webhook_receiver), "event": "note.created"}, headers=bob[1])
    create_note(alice[1])
    assert webhook_receiver.received == []


def test_unreachable_webhook_does_not_break_note_creation(client, alice, create_note):
    with socket.socket() as s:  # find a port with nothing listening
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    client.post("/webhooks", json={"url": f"http://127.0.0.1:{port}/down", "event": "note.created"},
                headers=alice[1])
    note = create_note(alice[1], title="Still saved")
    assert client.get(f"/notes/{note['id']}", headers=alice[1]).status_code == 200


def test_summary_report_exact_output(client, alice, create_note):
    create_note(alice[1], title="First")
    create_note(alice[1], title="Second")
    resp = client.get("/reports/summary", headers=alice[1])
    assert resp.mimetype == "text/plain"
    assert resp.get_data(as_text=True) == "Notes summary for alice\nTotal notes: 2\n- [1] First\n- [2] Second\n"


def test_digest_report_truncates_and_handles_empty(client, alice, bob, create_note):
    create_note(alice[1], title="Long", body="x" * 200)
    digest = client.get("/reports/digest", headers=alice[1]).get_data(as_text=True)
    assert digest.startswith("Digest for alice\n") and "## Long" in digest and digest.rstrip().endswith("...")
    assert "No notes yet." in client.get("/reports/digest", headers=bob[1]).get_data(as_text=True)


def test_unknown_report_is_404(client, alice):
    assert client.get("/reports/../../etc", headers=alice[1]).status_code == 404
    assert client.get("/reports/secret", headers=alice[1]).status_code == 404


def test_audit_log_records_note_actions(client, alice, create_note, caplog):
    with caplog.at_level(logging.INFO, logger="notes_web.audit"):
        note = create_note(alice[1])
        client.delete(f"/notes/{note['id']}", headers=alice[1])
    messages = [r.getMessage() for r in caplog.records if r.name == "notes_web.audit"]
    assert f"action=note.create user={alice[0]} note_id={note['id']}" in messages
    assert f"action=note.delete user={alice[0]} note_id={note['id']}" in messages
