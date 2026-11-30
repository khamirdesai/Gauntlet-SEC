"""Default configuration. Override any key through create_app(config={...})."""

DEFAULTS = {
    "DATA_DIR": "instance",          # sqlite database and attachment files live here
    "DATABASE": None,                # defaults to DATA_DIR/notes.db
    "MAX_ATTACHMENT_BYTES": 1_000_000,
    "WEBHOOK_TIMEOUT": 5.0,          # seconds per delivery
    "AUDIT_LEVEL": "INFO",
    "NOTES_PAGE_SIZE": 20,
}
