"""Outgoing webhooks: users register a URL per event and receive a JSON POST."""
from __future__ import annotations

import json
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from flask import Blueprint, abort, current_app, g, jsonify, request

from notes_web import audit
from notes_web.db import get_db, now
from notes_web.tokens import login_required

EVENTS = ("note.created", "note.deleted")
USER_AGENT = "notes-web/0.3 (+webhooks)"

bp = Blueprint("webhooks", __name__, url_prefix="/webhooks")


class WebhookError(ValueError):
    """The webhook registration is invalid."""


def register_webhook(user_id: int, url: str, event: str) -> int:
    if urlparse(url).scheme not in ("http", "https"):
        raise WebhookError("webhook URL must use http or https")
    if event not in EVENTS:
        raise WebhookError(f"unknown event {event!r}; expected one of {', '.join(EVENTS)}")
    conn = get_db()
    with conn:
        cur = conn.execute(
            "INSERT INTO webhooks (user_id, url, event, created_at) VALUES (?, ?, ?, ?)",
            (user_id, url, event, now()),
        )
    return int(cur.lastrowid)


def deliver(url: str, payload: dict, timeout: float) -> int:
    """POST the payload as JSON and return the HTTP status code."""
    body = json.dumps(payload, sort_keys=True).encode("utf-8")
    req = Request(url, data=body, method="POST",
                  headers={"Content-Type": "application/json", "User-Agent": USER_AGENT})
    with urlopen(req, timeout=timeout) as resp:
        return resp.status


def dispatch(user_id: int, event: str, payload: dict) -> list[dict]:
    """Deliver an event to every matching webhook. Failures are recorded, never raised."""
    hooks = get_db().execute(
        "SELECT id, url FROM webhooks WHERE user_id = ? AND event = ? ORDER BY id", (user_id, event)
    ).fetchall()
    results = []
    for hook in hooks:
        try:
            status = deliver(hook["url"], {"event": event, **payload}, current_app.config["WEBHOOK_TIMEOUT"])
            results.append({"webhook_id": hook["id"], "ok": 200 <= status < 300, "status": status})
        except (URLError, OSError, ValueError) as exc:
            results.append({"webhook_id": hook["id"], "ok": False, "error": str(exc)})
        audit.record("webhook.deliver", user_id, url=hook["url"], ok=results[-1]["ok"])
    return results


@bp.post("")
@login_required
def create_webhook():
    data = request.get_json(silent=True) or {}
    try:
        webhook_id = register_webhook(g.user_id, str(data.get("url", "")), str(data.get("event", "")))
    except WebhookError as exc:
        abort(400, description=str(exc))
    return jsonify(id=webhook_id), 201


@bp.get("")
@login_required
def list_webhooks():
    rows = get_db().execute(
        "SELECT id, url, event, created_at FROM webhooks WHERE user_id = ? ORDER BY id", (g.user_id,)
    ).fetchall()
    return jsonify(webhooks=[dict(r) for r in rows])
