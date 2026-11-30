"""Application factory."""
from __future__ import annotations

from pathlib import Path

import click
from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from notes_web import audit, db
from notes_web.config import DEFAULTS


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(DEFAULTS)
    if config:
        app.config.update(config)
    Path(app.config["DATA_DIR"]).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    audit.configure(app)

    from notes_web.notes import bp as notes_bp
    from notes_web.reports import bp as reports_bp
    from notes_web.tokens import bp as tokens_bp
    from notes_web.webhooks import bp as webhooks_bp

    for blueprint in (notes_bp, tokens_bp, webhooks_bp, reports_bp):
        app.register_blueprint(blueprint)

    @app.route("/health")
    def health():
        return jsonify(status="ok")

    @app.errorhandler(HTTPException)
    def json_error(exc: HTTPException):
        return jsonify(error=exc.name, message=exc.description), exc.code

    @app.cli.command("create-user")
    @click.argument("username")
    def create_user_command(username: str) -> None:
        """Create a user and print their first API token."""
        from notes_web.tokens import issue_token

        user_id = db.create_user(username)
        click.echo(issue_token(user_id, "cli"))

    return app
