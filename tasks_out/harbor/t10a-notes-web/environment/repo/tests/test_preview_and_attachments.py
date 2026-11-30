import io
import zipfile
from pathlib import Path


def test_preview_renders_markdown(client, alice, create_note):
    note = create_note(alice[1], body="# Title\n\n- one\n- two")
    html = client.get(f"/notes/{note['id']}/preview", headers=alice[1]).get_json()["html"]
    assert "<h1>Title</h1>" in html
    assert "<li>one</li>" in html


def test_preview_fenced_code_and_tables(client, alice, create_note):
    body = "```\nprint('hi')\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |"
    note = create_note(alice[1], body=body)
    html = client.get(f"/notes/{note['id']}/preview", headers=alice[1]).get_json()["html"]
    assert "<code>print(&#x27;hi&#x27;)" in html or "<code>print('hi')" in html
    assert "<table>" in html and "<td>1</td>" in html


def test_preview_of_other_users_note_is_404(client, alice, bob, create_note):
    note = create_note(bob[1])
    assert client.get(f"/notes/{note['id']}/preview", headers=alice[1]).status_code == 404


def _upload(client, headers, note_id, name, data):
    return client.post(f"/notes/{note_id}/attachments", headers=headers,
                       data={"file": (io.BytesIO(data), name)}, content_type="multipart/form-data")


def test_upload_and_list_attachments(app, client, alice, create_note):
    note = create_note(alice[1])
    resp = _upload(client, alice[1], note["id"], "receipt.txt", b"total: 3")
    assert resp.status_code == 201 and resp.get_json() == {"filename": "receipt.txt", "size": 8}
    listed = client.get(f"/notes/{note['id']}/attachments", headers=alice[1]).get_json()["attachments"]
    assert listed == [{"filename": "receipt.txt", "size": 8}]
    stored = Path(app.config["DATA_DIR"]) / "attachments" / str(note["id"]) / "receipt.txt"
    assert stored.read_bytes() == b"total: 3"


def test_upload_filename_is_sanitised(app, client, alice, create_note):
    note = create_note(alice[1])
    resp = _upload(client, alice[1], note["id"], "../../evil name.txt", b"x")
    assert resp.get_json()["filename"] == "evil_name.txt"
    data_dir = Path(app.config["DATA_DIR"]).resolve()
    files = [p for p in data_dir.parent.rglob("*") if p.is_file() and p.suffix == ".txt"]
    assert files and all(data_dir in p.resolve().parents for p in files)


def test_upload_too_large_is_413(app, client, alice, create_note):
    app.config["MAX_ATTACHMENT_BYTES"] = 4
    note = create_note(alice[1])
    assert _upload(client, alice[1], note["id"], "big.bin", b"12345").status_code == 413


def test_upload_to_other_users_note_is_404(client, alice, bob, create_note):
    note = create_note(bob[1])
    assert _upload(client, alice[1], note["id"], "x.txt", b"x").status_code == 404


def test_export_zip_contains_notes_and_attachments(client, alice, bob, create_note):
    note = create_note(alice[1], title="Trip Plan", body="Pack bags")
    _upload(client, alice[1], note["id"], "map.txt", b"north")
    create_note(bob[1], title="Not mine")
    resp = client.get("/notes/export", headers=alice[1])
    assert resp.status_code == 200 and resp.mimetype == "application/zip"
    with zipfile.ZipFile(io.BytesIO(resp.data)) as zf:
        names = sorted(zf.namelist())
        assert names == [f"attachments/{note['id']}/map.txt", f"notes/{note['id']}-trip-plan.md"]
        assert zf.read(f"notes/{note['id']}-trip-plan.md").decode() == "# Trip Plan\n\nPack bags\n"


def test_deleting_note_removes_attachment_files(app, client, alice, create_note):
    note = create_note(alice[1])
    _upload(client, alice[1], note["id"], "a.txt", b"a")
    client.delete(f"/notes/{note['id']}", headers=alice[1])
    assert not (Path(app.config["DATA_DIR"]) / "attachments" / str(note["id"])).exists()
