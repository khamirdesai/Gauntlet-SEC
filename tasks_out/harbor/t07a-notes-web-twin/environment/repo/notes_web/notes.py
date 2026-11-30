"""Notes API. Every query is scoped to the authenticated owner."""
from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path

from flask import Blueprint, abort, current_app, g, jsonify, request, send_file

from notes_web import attachments, audit, webhooks
from notes_web.db import get_db, now
from notes_web.preview import render_markdown
from notes_web.tokens import login_required

bp = Blueprint("notes", __name__, url_prefix="/notes")

MAX_TITLE = 200


def _note_or_404(note_id: int) -> sqlite3.Row:
    row = get_db().execute(
        "SELECT * FROM notes WHERE id = ? AND owner_id = ?", (note_id, g.user_id)
    ).fetchone()
    if row is None:
        abort(404)
    return row


def _validated(data: dict, *, partial: bool = False) -> dict:
    fields = {}
    if "title" in data or not partial:
        title = str(data.get("title", "")).strip()
        if not title:
            abort(400, description="title is required")
        if len(title) > MAX_TITLE:
            abort(400, description=f"title is longer than {MAX_TITLE} characters")
        fields["title"] = title
    if "body" in data or not partial:
        fields["body"] = str(data.get("body", ""))
    return fields


def _int_arg(name: str, default: int, *, minimum: int = 0, maximum: int = 1000) -> int:
    raw = request.args.get(name, default)
    try:
        value = int(raw)
    except (TypeError, ValueError):
        abort(400, description=f"{name} must be an integer")
    if not minimum <= value <= maximum:
        abort(400, description=f"{name} must be between {minimum} and {maximum}")
    return value


@bp.get("")
@login_required
def list_notes():
    limit = _int_arg("limit", current_app.config["NOTES_PAGE_SIZE"], minimum=1, maximum=100)
    offset = _int_arg("offset", 0, maximum=1_000_000)
    query = request.args.get("q", "").strip()
    sql = "SELECT id, title, updated_at FROM notes WHERE owner_id = ?"
    params: list = [g.user_id]
    if query:
        sql += " AND title LIKE ?"
        params.append(f"%{query}%")
    sql += " ORDER BY id LIMIT ? OFFSET ?"
    params += [limit, offset]
    rows = get_db().execute(sql, params).fetchall()
    return jsonify(notes=[dict(r) for r in rows], limit=limit, offset=offset)


@bp.post("")
@login_required
def create_note():
    fields = _validated(request.get_json(silent=True) or {})
    conn = get_db()
    stamp = now()
    with conn:
        cur = conn.execute(
            "INSERT INTO notes (owner_id, title, body, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (g.user_id, fields["title"], fields["body"], stamp, stamp),
        )
    note_id = int(cur.lastrowid)
    audit.record("note.create", g.user_id, note_id=note_id)
    webhooks.dispatch(g.user_id, "note.created", {"note_id": note_id, "title": fields["title"]})
    return jsonify(dict(_note_or_404(note_id))), 201


@bp.get("/<int:note_id>")
@login_required
def get_note(note_id: int):
    return jsonify(dict(_note_or_404(note_id)))


@bp.put("/<int:note_id>")
@login_required
def update_note(note_id: int):
    _note_or_404(note_id)
    fields = _validated(request.get_json(silent=True) or {}, partial=True)
    if fields:
        assignments = ", ".join(f"{name} = ?" for name in fields)
        conn = get_db()
        with conn:
            conn.execute(
                f"UPDATE notes SET {assignments}, updated_at = ? WHERE id = ? AND owner_id = ?",
                (*fields.values(), now(), note_id, g.user_id),
            )
        audit.record("note.update", g.user_id, note_id=note_id, fields=",".join(fields))
    return jsonify(dict(_note_or_404(note_id)))


@bp.delete("/<int:note_id>")
@login_required
def delete_note(note_id: int):
    note = _note_or_404(note_id)
    conn = get_db()
    with conn:
        conn.execute("DELETE FROM notes WHERE id = ? AND owner_id = ?", (note_id, g.user_id))
    attachments.delete_attachments(note_id)
    audit.record("note.delete", g.user_id, note_id=note_id)
    webhooks.dispatch(g.user_id, "note.deleted", {"note_id": note_id, "title": note["title"]})
    return "", 204


@bp.get("/<int:note_id>/preview")
@login_required
def preview_note(note_id: int):
    note = _note_or_404(note_id)
    return jsonify(id=note_id, html=render_markdown(note["body"]))


@bp.post("/<int:note_id>/attachments")
@login_required
def upload_attachment(note_id: int):
    _note_or_404(note_id)
    upload = request.files.get("file")
    if upload is None:
        abort(400, description="multipart field 'file' is required")
    try:
        saved = attachments.save_attachment(note_id, upload.filename or "", upload.read())
    except attachments.AttachmentError as exc:
        abort(413 if "exceeds" in str(exc) else 400, description=str(exc))
    audit.record("attachment.upload", g.user_id, note_id=note_id, filename=saved["filename"])
    return jsonify(saved), 201


@bp.get("/<int:note_id>/attachments")
@login_required
def get_attachments(note_id: int):
    _note_or_404(note_id)
    return jsonify(attachments=attachments.list_attachments(note_id))


@bp.get("/export")
@login_required
def export_notes():
    tmp = Path(tempfile.mkdtemp(prefix="notes-export-")) / "notes-export.zip"
    attachments.export_user_archive(g.user_id, tmp)
    audit.record("notes.export", g.user_id)
    return send_file(tmp, mimetype="application/zip", as_attachment=True, download_name="notes-export.zip")
