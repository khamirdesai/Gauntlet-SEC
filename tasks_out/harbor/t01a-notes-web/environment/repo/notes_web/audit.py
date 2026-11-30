"""Audit log lines on the `notes_web.audit` logger. Deployments attach their own handlers."""
from __future__ import annotations

import logging

from flask import Flask

logger = logging.getLogger("notes_web.audit")


def configure(app: Flask) -> None:
    logger.setLevel(app.config.get("AUDIT_LEVEL", "INFO"))


def record(action: str, user_id: int | None, **fields: object) -> None:
    detail = " ".join(f"{key}={value}" for key, value in sorted(fields.items()))
    logger.info("action=%s user=%s %s", action, user_id, detail)
