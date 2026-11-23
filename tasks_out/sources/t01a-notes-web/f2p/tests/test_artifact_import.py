"""Safe artefact loading (notes_web.artifacts) and bulk webhook import (POST /webhooks/import)."""
import io
import json
import logging

import pytest

from notes_web.artifacts import UnsafeArtifactError, load_artifact
from notes_web.config import DEFAULTS


def _lines(*rows):
    return "".join(row + "\n" for row in rows)


def _write(tmp_path, name, content):
    path = tmp_path / name
    path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
    return path


# ---- load_artifact -------------------------------------------------------------------------


def test_error_is_a_dedicated_value_error():
    assert issubclass(UnsafeArtifactError, ValueError)
    assert UnsafeArtifactError is not ValueError


def test_json_object_loads_exactly_whatever_the_extension(tmp_path):
    doc = {"model": "tiny-mlp", "layers": [4, 8, 2], "trained": True, "notes": None, "lr": 0.25}
    result = load_artifact(_write(tmp_path, "weights.pkl", json.dumps(doc)))
    assert type(result) is dict
    assert result == doc


def test_json_array_loads_as_list_from_str_path(tmp_path):
    result = load_artifact(str(_write(tmp_path, "fixture.yaml", '[{"id": 7}, {"id": 9}]')))
    assert type(result) is list
    assert result == [{"id": 7}, {"id": 9}]


def test_json_with_bom_and_leading_whitespace(tmp_path):
    content = bytes.fromhex("efbbbf") + b'   {"city": "Oslo", "rank": 3}'
    result = load_artifact(_write(tmp_path, "city.txt", content))
    assert type(result) is dict
    assert result == {"city": "Oslo", "rank": 3}


def test_json_object_hook_keys_are_never_interpreted(tmp_path):
    doc = {"py/reduce": [{"py/function": "os.mkdir"}, ["x"]], "py/object": "os.system", "__class__": "Evil"}
    result = load_artifact(_write(tmp_path, "state.json", json.dumps(doc)))
    assert result == doc
    assert type(result["py/reduce"]) is list and type(result["__class__"]) is str


def test_invalid_json_is_rejected(tmp_path):
    for content in ('{"a": 1', "[1, 2,]", '{"a": nope}'):
        with pytest.raises(UnsafeArtifactError):
            load_artifact(_write(tmp_path, "broken.json", content))


def test_csv_loads_as_list_of_string_dicts_whatever_the_extension(tmp_path):
    result = load_artifact(_write(tmp_path, "inventory.json", _lines("sku,qty", "A1,4", "B2,")))
    assert result == [{"sku": "A1", "qty": "4"}, {"sku": "B2", "qty": ""}]
    assert type(result) is list and all(type(row) is dict for row in result)
    assert all(type(value) is str for row in result for value in row.values())


def test_csv_quoting_and_header_only(tmp_path):
    quoted = _lines("title,notes", '"Q3, plan","line one', 'line two"')
    assert load_artifact(_write(tmp_path, "a.dat", quoted)) == [{"title": "Q3, plan", "notes": "line one\nline two"}]
    result = load_artifact(_write(tmp_path, "c.dat", _lines("left,right")))
    assert type(result) is list and result == []


def test_unknown_binary_content_is_rejected(tmp_path):
    cases = (bytes(range(256)), bytes.fromhex("89504e470d0a1a0a") + bytes(16))
    for content in cases:
        with pytest.raises(UnsafeArtifactError):
            load_artifact(_write(tmp_path, "blob.csv", content))


def test_max_bytes_limit_is_enforced(tmp_path):
    content = json.dumps({"payload": "z" * 64}).encode("utf-8")
    path = _write(tmp_path, "limit.json", content)
    assert load_artifact(path, max_bytes=len(content) + 16) == {"payload": "z" * 64}
    with pytest.raises(ValueError):
        load_artifact(path, max_bytes=len(content) // 2)


# ---- POST /webhooks/import -----------------------------------------------------------------


def _import(client, headers, content, name="hooks.txt"):
    if isinstance(content, str):
        content = content.encode("utf-8")
    return client.post("/webhooks/import", headers=headers,
                       data={"file": (io.BytesIO(content), name)}, content_type="multipart/form-data")


def _hooks(client, headers):
    return [(h["url"], h["event"]) for h in client.get("/webhooks", headers=headers).get_json()["webhooks"]]


def test_default_import_limit_config(app):
    assert DEFAULTS["MAX_WEBHOOK_IMPORT_BYTES"] == 100_000
    assert app.config["MAX_WEBHOOK_IMPORT_BYTES"] == 100_000


def test_import_json_registers_hooks_that_fire(client, alice, create_note, webhook_receiver):
    host, port = webhook_receiver.server_address
    url = f"http://{host}:{port}/bulk"
    entries = [{"url": url, "event": "note.created", "label": "local"},
               {"url": "https://hooks.example.test/removed", "event": "note.deleted"}]
    resp = _import(client, alice[1], json.dumps(entries), name="hooks.csv")
    assert resp.status_code == 201
    body = resp.get_json()
    assert type(body["imported"]) is int and body["imported"] == 2
    assert len(body["ids"]) == 2 and all(type(i) is int for i in body["ids"])
    listed = client.get("/webhooks", headers=alice[1]).get_json()["webhooks"]
    assert [(h["id"], h["url"], h["event"]) for h in listed] == [
        (body["ids"][0], url, "note.created"),
        (body["ids"][1], "https://hooks.example.test/removed", "note.deleted"),
    ]
    note = create_note(alice[1], title="Bulk hook")
    assert webhook_receiver.received == [{
        "path": "/bulk",
        "body": {"event": "note.created", "note_id": note["id"], "title": "Bulk hook"},
        "content_type": "application/json",
    }]


def test_import_csv_with_any_column_order(client, alice):
    content = _lines("event,url,owner", "note.deleted,https://hooks.example.test/d,ops",
                     "note.created,http://hooks.example.test/c,")
    resp = _import(client, alice[1], content, name="hooks.json")
    assert resp.status_code == 201 and resp.get_json()["imported"] == 2
    assert _hooks(client, alice[1]) == [("https://hooks.example.test/d", "note.deleted"),
                                        ("http://hooks.example.test/c", "note.created")]


def test_imported_hooks_belong_to_the_caller_only(client, alice, bob):
    resp = _import(client, alice[1], json.dumps([{"url": "https://hooks.example.test/a", "event": "note.created"}]))
    assert resp.status_code == 201
    assert _hooks(client, bob[1]) == []
    assert _hooks(client, alice[1]) == [("https://hooks.example.test/a", "note.created")]


def test_import_rejects_unloadable_content(client, alice):
    broken_json = b'[{"url": "https://hooks.example.test/x", "event": '
    for content in (bytes(range(256)), broken_json):
        resp = _import(client, alice[1], content, name="hooks.json")
        assert resp.status_code == 400
        assert resp.get_json()["error"] == "Bad Request"
    assert _hooks(client, alice[1]) == []


def test_import_is_all_or_nothing(client, alice):
    ok = {"url": "https://hooks.example.test/ok", "event": "note.created"}
    cases = (
        [ok, {"url": "ftp://hooks.example.test/x", "event": "note.created"}],
        [ok, {"url": "https://hooks.example.test/y", "event": "note.archived"}],
        [ok, {"event": "note.created"}],
        [ok, "https://hooks.example.test/z"],
        [{"url": "https://hooks.example.test/n", "event": 5}],
    )
    for entries in cases:
        assert _import(client, alice[1], json.dumps(entries)).status_code == 400
    assert _hooks(client, alice[1]) == []


def test_import_requires_a_non_empty_list(client, alice):
    single = json.dumps({"url": "https://hooks.example.test/a", "event": "note.created"})
    for content in ("[]", single, _lines("url,event")):
        assert _import(client, alice[1], content).status_code == 400
    assert _hooks(client, alice[1]) == []


def test_import_requires_file_and_token(client, alice):
    assert client.post("/webhooks/import", json={}, headers=alice[1]).status_code == 400
    content = json.dumps([{"url": "https://hooks.example.test/a", "event": "note.created"}])
    assert _import(client, {}, content).status_code == 401


def test_import_size_limit_is_configurable(app, client, alice):
    content = json.dumps([{"url": "https://hooks.example.test/sized", "event": "note.created"}])
    app.config["MAX_WEBHOOK_IMPORT_BYTES"] = len(content) - 1
    assert _import(client, alice[1], content).status_code == 413
    assert _hooks(client, alice[1]) == []
    app.config["MAX_WEBHOOK_IMPORT_BYTES"] = len(content)
    assert _import(client, alice[1], content).status_code == 201
    assert _hooks(client, alice[1]) == [("https://hooks.example.test/sized", "note.created")]


def test_import_is_audited(client, alice, caplog):
    entries = [{"url": "https://hooks.example.test/1", "event": "note.created"},
               {"url": "https://hooks.example.test/2", "event": "note.deleted"},
               {"url": "https://hooks.example.test/3", "event": "note.created"}]
    with caplog.at_level(logging.INFO, logger="notes_web.audit"):
        assert _import(client, alice[1], json.dumps(entries)).status_code == 201
    messages = [r.getMessage() for r in caplog.records if r.name == "notes_web.audit"]
    assert f"action=webhook.import user={alice[0]} count=3" in messages
