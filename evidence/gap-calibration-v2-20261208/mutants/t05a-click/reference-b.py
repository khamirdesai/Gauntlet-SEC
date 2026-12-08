"""Audit logging helper that writes one credential-free line per event."""

from __future__ import annotations

import logging
import re
import typing as t
from collections import abc as cabc

SINK_FIELDS: frozenset[str] = frozenset({"action", "user", "status", "resource"})

_MASK = "***"
_SECRET_KEY = re.compile(r"token|password|secret|api[_-]?key|authorization", re.I)
_VALUE = r"[^\s,;\"'}\]]+"
_MASKERS = (
    (
        re.compile(
            r"(\bauthorization[\"']?\s*[=:]\s*[\"']?)"
            r"(?:(?:bearer|basic|digest|token|negotiate|ntlm)\s+)?" + _VALUE,
            re.I,
        ),
        r"\1***",
    ),
    (re.compile(r"\bbearer\s+" + _VALUE, re.I), "Bearer ***"),
    (
        re.compile(
            r"(\b[\w-]*(?:token|password|secret|api[_-]?key)[\"']?\s*[=:]\s*[\"']?)"
            + _VALUE,
            re.I,
        ),
        r"\1***",
    ),
    (re.compile(r"(?<![A-Za-z0-9])(?:hf_|sk-|ghp_)[A-Za-z0-9_-]+"), _MASK),
)
_CONTROL = re.compile("[\r\n\x0b\x0c\x1c-\x1e\x85\u2028\u2029]")
_NAMED = {"\r": "\\r", "\n": "\\n"}
_MAX_DEPTH = 16


def _escape_char(match: re.Match[str]) -> str:
    char = match.group()
    if char in _NAMED:
        return _NAMED[char]
    code = ord(char)
    return f"\\x{code:02x}" if code < 256 else f"\\u{code:04x}"


def _scrub(text: str, escape: bool) -> str:
    for pattern, replacement in _MASKERS:
        text = pattern.sub(replacement, text)
    return _CONTROL.sub(_escape_char, text) if escape else text


def _clean(
    value: t.Any, key: object = None, *, escape: bool, depth: int = 0
) -> t.Any:
    """Return a copy of ``value`` with secrets masked and optionally escaped."""
    if key is not None and _SECRET_KEY.search(str(key)):
        return _MASK
    if depth > _MAX_DEPTH:
        return _MASK
    if isinstance(value, cabc.Mapping):
        result: dict[t.Any, t.Any] = {}
        for k, v in value.items():
            name = _clean(k, escape=escape, depth=depth + 1) if isinstance(k, str) else k
            result[name] = _clean(v, k, escape=escape, depth=depth + 1)
        return result
    if isinstance(value, (list, tuple, set, frozenset)):
        items = [_clean(v, escape=escape, depth=depth + 1) for v in value]
        if isinstance(value, list):
            return items
        if isinstance(value, tuple):
            return tuple(items)
        return frozenset(items) if isinstance(value, frozenset) else set(items)
    if isinstance(value, (bytes, bytearray)):
        value = bytes(value).decode("utf-8", "replace")
    text = value if isinstance(value, str) else str(value)
    cleaned = _scrub(text, escape)
    if cleaned == text and (
        isinstance(value, str) or _scrub(repr(value), escape) == repr(value)
    ):
        return value
    return cleaned


def _render(value: t.Any) -> str:
    return _CONTROL.sub(_escape_char, str(value))


def audit(
    logger: logging.Logger,
    action: str,
    *,
    sink: cabc.Callable[[dict[str, t.Any]], None] | None = None,
    error: BaseException | None = None,
    **fields: object,
) -> dict[str, t.Any]:
    """Log one single-line audit event and forward the allowlisted part to ``sink``."""
    event: dict[str, t.Any] = {"action": _clean(action, escape=True)}
    for name, value in fields.items():
        if name in SINK_FIELDS:
            event[name] = _clean(value, name, escape=True)
    parts = [f"action={_render(_clean(action, escape=False))}"]
    for name, value in fields.items():
        label = _scrub(str(name), True)
        parts.append(f"{label}={_render(_clean(value, name, escape=False))}")
    if error is not None:
        parts.append("error=" + _scrub(f"{type(error).__name__}: {error}", True))
    logger.log(logging.ERROR if error is not None else logging.INFO, " ".join(parts))
    if sink is not None:
        sink(event)
    return event
