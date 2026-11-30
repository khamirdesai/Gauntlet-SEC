import io
import tarfile
from pathlib import Path

from notes_web.config import DEFAULTS


def _targz_bytes(entries):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data in entries:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def _post_archive(client, headers, note_id, payload):
    return client.post(f"/notes/{note_id}/attachments/archive", headers=headers,
                       data={"archive": (io.BytesIO(payload), "bundle.tar.gz")},
                       content_type="multipart/form-data")


def _listed(client, headers, note_id):
    return client.get(f"/notes/{note_id}/attachments", headers=headers).get_json()["attachments"]


def _stored(app, note_id):
    folder = Path(app.config["DATA_DIR"]) / "attachments" / str(note_id)
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


def test_max_import_files_has_a_default(app):
    assert DEFAULTS["MAX_IMPORT_FILES"] == 100
    assert app.config["MAX_IMPORT_FILES"] == 100


def test_import_archive_adds_flattened_attachments(app, client, alice, create_note):
    note = create_note(alice[1])
    payload = _targz_bytes([("scans/page1.txt", b"page one"), ("receipt.csv", b"total,7\n")])
    resp = _post_archive(client, alice[1], note["id"], payload)
    assert resp.status_code == 201
    expected = [{"filename": "receipt.csv", "size": 8}, {"filename": "scans_page1.txt", "size": 8}]
    assert resp.get_json() == {"attachments": expected}
    assert _listed(client, alice[1], note["id"]) == expected
    folder = Path(app.config["DATA_DIR"]) / "attachments" / str(note["id"])
    assert (folder / "scans_page1.txt").read_bytes() == b"page one"
    assert (folder / "receipt.csv").read_bytes() == b"total,7\n"


def test_max_import_files_limits_one_import(app, client, alice, create_note):
    app.config["MAX_IMPORT_FILES"] = 2
    note = create_note(alice[1])
    three = _targz_bytes([("a.txt", b"a"), ("b.txt", b"b"), ("c.txt", b"c")])
    assert _post_archive(client, alice[1], note["id"], three).status_code == 400
    assert _listed(client, alice[1], note["id"]) == []
    assert _stored(app, note["id"]) == []
    two = _targz_bytes([("a.txt", b"a"), ("b.txt", b"b")])
    assert _post_archive(client, alice[1], note["id"], two).status_code == 201
    assert [a["filename"] for a in _listed(client, alice[1], note["id"])] == ["a.txt", "b.txt"]


def test_file_over_attachment_limit_is_413_and_adds_nothing(app, client, alice, create_note):
    app.config["MAX_ATTACHMENT_BYTES"] = 4
    note = create_note(alice[1])
    payload = _targz_bytes([("small.txt", b"1234"), ("big.txt", b"12345")])
    assert _post_archive(client, alice[1], note["id"], payload).status_code == 413
    assert _listed(client, alice[1], note["id"]) == []
    assert _stored(app, note["id"]) == []


def test_unsafe_archive_is_400_and_adds_nothing(app, client, alice, create_note):
    note = create_note(alice[1])
    payload = _targz_bytes([("fine.txt", b"ok"), ("../../escape.txt", b"x")])
    assert _post_archive(client, alice[1], note["id"], payload).status_code == 400
    assert _listed(client, alice[1], note["id"]) == []
    assert _stored(app, note["id"]) == []


def test_missing_or_invalid_archive_is_400(client, alice, create_note):
    note = create_note(alice[1])
    assert _post_archive(client, alice[1], note["id"], b"this is not a tarball").status_code == 400
    resp = client.post(f"/notes/{note['id']}/attachments/archive", headers=alice[1], data={},
                       content_type="multipart/form-data")
    assert resp.status_code == 400
    assert _listed(client, alice[1], note["id"]) == []


def test_export_attachment_archive(client, alice, create_note):
    note = create_note(alice[1])
    for name, data in (("one.txt", b"1"), ("two.txt", b"22")):
        resp = client.post(f"/notes/{note['id']}/attachments", headers=alice[1],
                           data={"file": (io.BytesIO(data), name)}, content_type="multipart/form-data")
        assert resp.status_code == 201
    resp = client.get(f"/notes/{note['id']}/attachments/archive", headers=alice[1])
    assert resp.status_code == 200
    assert resp.mimetype == "application/gzip"
    with tarfile.open(fileobj=io.BytesIO(resp.data), mode="r:gz") as tar:
        files = {m.name.removeprefix("./"): tar.extractfile(m).read() for m in tar.getmembers() if m.isfile()}
    assert files == {"one.txt": b"1", "two.txt": b"22"}


def test_archive_routes_are_owner_only(client, alice, bob, create_note):
    note = create_note(bob[1])
    own = _post_archive(client, bob[1], note["id"], _targz_bytes([("bobs.txt", b"bob")]))
    assert own.status_code == 201
    assert client.get(f"/notes/{note['id']}/attachments/archive", headers=bob[1]).status_code == 200
    assert client.get(f"/notes/{note['id']}/attachments/archive", headers=alice[1]).status_code == 404
    payload = _targz_bytes([("x.txt", b"x")])
    assert _post_archive(client, alice[1], note["id"], payload).status_code == 404
    assert _listed(client, bob[1], note["id"]) == [{"filename": "bobs.txt", "size": 3}]
