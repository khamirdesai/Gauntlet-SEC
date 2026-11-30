"""Plain-text reports rendered from the Jinja2 templates bundled in report_templates/."""
from __future__ import annotations

from pathlib import Path

from flask import Blueprint, Response, abort, g
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from notes_web.db import get_db, get_user
from notes_web.tokens import login_required

TEMPLATE_DIR = Path(__file__).parent / "report_templates"
REPORTS = {"summary": "summary.txt", "digest": "digest.txt"}

_env = Environment(
    loader=FileSystemLoader(TEMPLATE_DIR),
    undefined=StrictUndefined,
    autoescape=False,  # plain-text output
    trim_blocks=True,
    lstrip_blocks=True,
    keep_trailing_newline=True,
)

bp = Blueprint("reports", __name__, url_prefix="/reports")


def render_report(kind: str, user_id: int) -> str:
    if kind not in REPORTS:
        raise KeyError(kind)
    user = get_user(user_id)
    notes = get_db().execute(
        "SELECT id, title, body, updated_at FROM notes WHERE owner_id = ? ORDER BY id", (user_id,)
    ).fetchall()
    template = _env.get_template(REPORTS[kind])
    return template.render(username=user["username"], notes=[dict(n) for n in notes])


@bp.get("/<kind>")
@login_required
def get_report(kind: str):
    try:
        text = render_report(kind, g.user_id)
    except KeyError:
        abort(404, description=f"unknown report {kind!r}")
    return Response(text, mimetype="text/plain")
