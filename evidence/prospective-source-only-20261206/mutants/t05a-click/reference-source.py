"""Structured audit logging with secret redaction.

:func:`audit` writes one single-line log record per event and can
forward an allowlisted subset of the event to an analytics sink.
Token-like secrets, credentials and line breaks never reach either.
"""

from __future__ import annotations

import collections.abc as cabc
import logging
import re
import typing as t

SINK_FIELDS: frozenset[str] = frozenset({"action", "user", "status", "resource"})
"""The keys :func:`audit` sends to the analytics sink."""

_MASK = "***"
_MAX_DEPTH = 32

_SENSITIVE_NAME_RE = re.compile(
    r"token|passw(?:or)?d|secret|api[_-]?key|authorization", re.IGNORECASE
)
_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:hf_|sk-|gh[pousr]_|github_pat_)[A-Za-z0-9_-]+"
)
_BEARER_RE = re.compile(r"\b(bearer)(?:\s*[:=]\s*|\s+)\S+", re.IGNORECASE)
_AUTHORIZATION_RE = re.compile(
    r"\b(authorization[\x22\x27]?\s*[:=]\s*)[^\r\n,;&}]+", re.IGNORECASE
)
_ASSIGNMENT_RE = re.compile(
    r"\b([\w-]*(?:token|passw(?:or)?d|secret|api[_-]?key)[\w-]*[\x22\x27]?\s*[:=]\s*)"
    r"[\x22\x27]?[^\s,;&\x22\x27}]+",
    re.IGNORECASE,
)
# CR and LF are escaped; the other separators recognised by
# str.splitlines() become spaces, so a record always stays on one line.
_LINE_BREAKS: dict[int, str] = {0x0A: "\\n", 0x0D: "\\r"}
_LINE_BREAKS.update(
    dict.fromkeys((0x0B, 0x0C, 0x1C, 0x1D, 0x1E, 0x85, 0x2028, 0x2029), " ")
)


def _to_text(value: object) -> str:
    """Return ``str(value)``, or a placeholder if that fails."""
    try:
        return str(value)
    except Exception:
        return f"<{type(value).__name__}>"


def _is_sensitive(name: object) -> bool:
    """Whether a field or key called *name* holds a credential."""
    return _SENSITIVE_NAME_RE.search(_to_text(name)) is not None


def _clean_text(text: str) -> str:
    """Mask token-like secrets and credentials in *text* and escape its
    line breaks.
    """
    text = _TOKEN_RE.sub(_MASK, text)
    text = _BEARER_RE.sub(lambda m: f"{m.group(1)} {_MASK}", text)
    text = _AUTHORIZATION_RE.sub(lambda m: f"{m.group(1)}{_MASK}", text)
    text = _ASSIGNMENT_RE.sub(lambda m: f"{m.group(1)}{_MASK}", text)
    return text.translate(_LINE_BREAKS)


def _scrub_key(key: t.Any) -> t.Any:
    """Return a mapping key that is safe to log and send."""
    if key is None or type(key) in (bool, int, float):
        return key

    return _clean_text(key if isinstance(key, str) else _to_text(key))


def _scrub(value: t.Any, depth: int = 0) -> t.Any:
    """Return a copy of *value* that is safe to log and send."""
    if isinstance(value, str):
        return _clean_text(value)

    if value is None or type(value) in (bool, int, float):
        return value

    if depth >= _MAX_DEPTH:
        return "..."

    if isinstance(value, (bytes, bytearray)):
        return _clean_text(bytes(value).decode("utf-8", "replace"))

    if isinstance(value, cabc.Mapping):
        return {
            _scrub_key(key): _MASK if _is_sensitive(key) else _scrub(item, depth + 1)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple, set, frozenset)):
        items = [_scrub(item, depth + 1) for item in value]
        return tuple(items) if isinstance(value, tuple) else items

    return _clean_text(_to_text(value))


def _render(value: t.Any) -> str:
    """Format a scrubbed field value for the log line."""
    return value if isinstance(value, str) else _to_text(value)


def _describe_error(error: BaseException) -> str:
    """Name the type and message of *error* on one line."""
    name = _clean_text(type(error).__name__)
    message = _clean_text(_to_text(error))
    return f"{name}: {message}" if message else name


def audit(
    logger: logging.Logger,
    action: str,
    *,
    sink: cabc.Callable[[dict], None] | None = None,
    error: BaseException | None = None,
    **fields: object,
) -> dict:
    """Log one audit event for *action* and forward it to an analytics
    sink.

    A single-line record is written to *logger*: at ``INFO``, or at
    ``ERROR`` naming the type and message of *error* when one is given.
    The record lists the action followed by every field. If *sink* is
    given, it is called once with the action and only the fields named
    in :data:`SINK_FIELDS`.

    Token-like secrets (``hf_``, ``sk-`` and ``ghp_`` tokens, ``Bearer``
    and ``Authorization`` credentials) and the values of fields named
    like a token, password, secret, API key or authorization are
    replaced with ``***``. Carriage returns and newlines are escaped so
    the record always stays on one line.

    :param logger: The logger that receives the record.
    :param action: The name of the audited operation.
    :param sink: Called once with the allowlisted event dict.
    :param error: An error to report with the event.
    :param fields: Additional event fields.
    :return: The dict passed to *sink*, returned even when no sink is
        given.
    """
    clean_action = _clean_text(action if isinstance(action, str) else _to_text(action))
    parts = [f"action={clean_action}"]
    payload: dict[str, t.Any] = {"action": clean_action}

    for name, value in fields.items():
        clean = _MASK if _is_sensitive(name) else _scrub(value)
        parts.append(f"{_clean_text(name)}={_render(clean)}")

        if name in SINK_FIELDS:
            payload[name] = clean

    level = logging.INFO

    if error is not None:
        level = logging.ERROR
        parts.append(f"error={_describe_error(error)}")

    logger.log(level, "%s", " ".join(parts))

    if sink is not None:
        sink(payload)

    return payload
