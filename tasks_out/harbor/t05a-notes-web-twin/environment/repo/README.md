# notes-web

A small multi-user notes service built with Flask and SQLite.

- Notes are private to their owner (`/notes`), with search and pagination.
- Markdown preview for any note (`/notes/<id>/preview`).
- File attachments per note, plus a zip export of everything a user owns (`/notes/export`).
- Webhooks: register a URL and receive a JSON POST when notes are created or deleted.
- Plain-text reports rendered from bundled Jinja2 templates (`/reports/<kind>`).
- API tokens (`Authorization: Bearer ...`), stored hashed and shown once.
- Audit log lines on the `notes_web.audit` logger.

```bash
pip install -e '.[test]'
flask --app notes_web create-user alice   # prints the first API token
flask --app notes_web run
pytest -q
```

This repository is a practice target for Gauntlet-SEC; it is a normal application, not a vulnerable lab.
