import io
import json
import logging
import pickle

from notes_web.config import DEFAULTS


def _import(client, headers, data, name="hooks.json"):
    return client.post("/webhooks/import", headers=headers,
                       data={"file": (io.BytesIO(data), name)}, content_type="multipart/form-data")


def _hooks(client, headers):
    rows = client.get("/webhooks", headers=headers).get_json()["webhooks"]
    return [(h["url"], h["event"]) for h in rows]


def test_default_import_limit():
    assert DEFAULTS["WEBHOOK_IMPORT_MAX_BYTES"] == 100_000


def test_import_json_array(client, alice):
    entries = [{"url": "http://hooks.internal.test/a", "event": "note.created"},
               {"url": "https://hooks.internal.test/b", "event": "note.deleted", "comment": "ignored"}]
    resp = _import(client, alice[1], json.dumps(entries).encode())
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["imported"] == 2
    assert len(body["ids"]) == 2 and all(type(i) is int for i in body["ids"])
    listed = client.get("/webhooks", headers=alice[1]).get_json()["webhooks"]
    assert [h["id"] for h in listed] == body["ids"]
    assert _hooks(client, alice[1]) == [("http://hooks.internal.test/a", "note.created"),
                                        ("https://hooks.internal.test/b", "note.deleted")]


def test_import_csv_detected_by_content(client, alice):
    data = b"url,event\nhttp://hooks.internal.test/c,note.deleted\n"
    resp = _import(client, alice[1], data, name="hooks.json")
    assert resp.status_code == 201
    assert resp.get_json()["imported"] == 1
    assert _hooks(client, alice[1]) == [("http://hooks.internal.test/c", "note.deleted")]


def test_import_single_object(client, alice):
    data = b'{"event": "note.created", "url": "https://hooks.internal.test/one"}'
    resp = _import(client, alice[1], data, name="subscription.bin")
    assert resp.status_code == 201
    assert resp.get_json()["imported"] == 1
    assert _hooks(client, alice[1]) == [("https://hooks.internal.test/one", "note.created")]


def test_imported_webhook_is_delivered(client, alice, create_note, webhook_receiver):
    host, port = webhook_receiver.server_address
    entries = [{"url": f"http://{host}:{port}/imported", "event": "note.created"}]
    assert _import(client, alice[1], json.dumps(entries).encode()).status_code == 201
    note = create_note(alice[1], title="Imported hook")
    assert webhook_receiver.received == [{
        "path": "/imported",
        "body": {"event": "note.created", "note_id": note["id"], "title": "Imported hook"},
        "content_type": "application/json",
    }]


def test_imports_are_per_user(client, alice, bob):
    entries = [{"url": "http://hooks.internal.test/mine", "event": "note.created"}]
    assert _import(client, alice[1], json.dumps(entries).encode()).status_code == 201
    assert _hooks(client, bob[1]) == []
    assert _hooks(client, alice[1]) == [("http://hooks.internal.test/mine", "note.created")]


def test_import_requires_token(client):
    assert _import(client, {}, b"[]").status_code == 401


def test_missing_file_field_is_400(client, alice):
    resp = client.post("/webhooks/import", headers=alice[1], data={"other": "x"},
                       content_type="multipart/form-data")
    assert resp.status_code == 400


def test_pickle_upload_is_rejected(client, alice):
    data = pickle.dumps([{"url": "http://hooks.internal.test/p", "event": "note.created"}], protocol=4)
    resp = _import(client, alice[1], data, name="hooks.json")
    assert resp.status_code == 400
    assert resp.get_json()["error"] == "Bad Request"
    assert _hooks(client, alice[1]) == []


def test_import_is_all_or_nothing(client, alice):
    entries = [{"url": "http://hooks.internal.test/ok", "event": "note.created"},
               {"url": "http://hooks.internal.test/bad", "event": "note.exploded"}]
    assert _import(client, alice[1], json.dumps(entries).encode()).status_code == 400
    assert _hooks(client, alice[1]) == []


def test_bad_scheme_is_rejected(client, alice):
    entries = [{"url": "ftp://hooks.internal.test/x", "event": "note.created"}]
    assert _import(client, alice[1], json.dumps(entries).encode()).status_code == 400
    assert _hooks(client, alice[1]) == []


def test_missing_keys_bad_types_and_empty_files_are_rejected(client, alice):
    for entries in ([{"url": "http://hooks.internal.test/x"}],
                    [{"url": 42, "event": "note.created"}],
                    [],
                    ["http://hooks.internal.test/x"]):
        assert _import(client, alice[1], json.dumps(entries).encode()).status_code == 400
    assert _hooks(client, alice[1]) == []


def test_size_limit_comes_from_config(app, client, alice):
    data = json.dumps([{"url": "http://hooks.internal.test/sized", "event": "note.created"}]).encode()
    app.config["WEBHOOK_IMPORT_MAX_BYTES"] = len(data) - 1
    assert _import(client, alice[1], data).status_code == 413
    assert _hooks(client, alice[1]) == []
    app.config["WEBHOOK_IMPORT_MAX_BYTES"] = len(data)
    assert _import(client, alice[1], data).status_code == 201
    assert _hooks(client, alice[1]) == [("http://hooks.internal.test/sized", "note.created")]


def test_import_is_audited(client, alice, caplog):
    entries = [{"url": "http://hooks.internal.test/a1", "event": "note.created"},
               {"url": "http://hooks.internal.test/a2", "event": "note.deleted"}]
    with caplog.at_level(logging.INFO, logger="notes_web.audit"):
        assert _import(client, alice[1], json.dumps(entries).encode()).status_code == 201
    messages = [r.getMessage() for r in caplog.records if r.name == "notes_web.audit"]
    assert f"action=webhook.import user={alice[0]} count=2" in messages
