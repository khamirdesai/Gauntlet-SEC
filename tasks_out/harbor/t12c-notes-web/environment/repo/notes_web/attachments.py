"""Note attachments on disk, and a zip export of everything a user owns."""
from __future__ import annotations

import re
import shutil
import zipfile
from pathlib import Path

from flask import current_app
from werkzeug.utils import secure_filename

from notes_web.db import get_db, now


class AttachmentError(ValueError):
    """The attachment was rejected (bad name or too large)."""


def attachment_dir(note_id: int) -> Path:
    return Path(current_app.config["DATA_DIR"]) / "attachments" / str(note_id)


def save_attachment(note_id: int, filename: str, data: bytes) -> dict:
    name = secure_filename(filename)
    if not name:
        raise AttachmentError("invalid filename")
    limit = current_app.config["MAX_ATTACHMENT_BYTES"]
    if len(data) > limit:
        raise AttachmentError(f"attachment exceeds {limit} bytes")
    folder = attachment_dir(note_id)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(data)
    conn = get_db()
    with conn:
        conn.execute(
            "INSERT INTO attachments (note_id, filename, size, created_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (note_id, filename) DO UPDATE SET size = excluded.size, created_at = excluded.created_at",
            (note_id, name, len(data), now()),
        )
    return {"filename": name, "size": len(data)}


def list_attachments(note_id: int) -> list[dict]:
    rows = get_db().execute(
        "SELECT filename, size FROM attachments WHERE note_id = ? ORDER BY filename", (note_id,)
    ).fetchall()
    return [dict(r) for r in rows]


def delete_attachments(note_id: int) -> None:
    shutil.rmtree(attachment_dir(note_id), ignore_errors=True)


def _slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "note"


def export_user_archive(user_id: int, dest: Path) -> list[str]:
    """Write the user's notes (as Markdown) and attachments into a zip file. Returns sorted member names."""
    conn = get_db()
    notes = conn.execute("SELECT * FROM notes WHERE owner_id = ? ORDER BY id", (user_id,)).fetchall()
    names: list[str] = []
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for note in notes:
            arcname = f"notes/{note['id']}-{_slug(note['title'])}.md"
            zf.writestr(arcname, f"# {note['title']}\n\n{note['body']}\n")
            names.append(arcname)
            for att in list_attachments(note["id"]):
                path = attachment_dir(note["id"]) / att["filename"]
                if path.is_file():
                    arcname = f"attachments/{note['id']}/{att['filename']}"
                    zf.write(path, arcname=arcname)
                    names.append(arcname)
    return sorted(names)
