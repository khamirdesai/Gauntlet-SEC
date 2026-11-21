"""Redacts error.args in place then logs exc_info; chained __cause__/__context__ messages and __notes__ are logged raw (and the caller's exception is mutated)."""

import hashlib
import logging
import re
from collections.abc import Callable, Mapping

VARIANT = "a"

SINK_FIELDS: frozenset[str] = frozenset({"action", "user", "status", "resource"})

_TOKEN = re.compile(
    r"(?i:\bbearer\s+[A-Za-z0-9._~+/=-]+)"
    r"|(?<![A-Za-z0-9])(?:hf_[A-Za-z0-9]{6,}|sk-[A-Za-z0-9_-]{6,}|ghp_[A-Za-z0-9]{6,})"
)
_SECRET_NAME = re.compile(r"(?i)(token|passw|secret|api[_-]?key|authorization|credential)")
_DROP = object()
_BUFFER: list[dict] = []


def _replacement(secret: str) -> str:
    if VARIANT == "b":
        return "sha256:" + hashlib.sha256(secret.encode()).hexdigest()[:8]
    if VARIANT == "c":
        return ""
    return "***"


def _redact_text(text: str) -> str:
    return _TOKEN.sub(lambda m: _replacement(m.group(0)), text)


def _neutralise_crlf(text: str) -> str:
    return text.replace("\r", "\\r").replace("\n", "\\n")


def _redact_value(value, key=""):
    """Redacted copy of a field value; _DROP when the whole field must go (variant c)."""
    if key and _SECRET_NAME.search(str(key)):
        return _DROP if VARIANT == "c" else _replacement(str(value))
    if isinstance(value, Mapping):
        out = {}
        for k, v in value.items():
            clean = _redact_value(v, k)
            if clean is not _DROP:
                out[_neutralise_crlf(_redact_text(str(k)))] = clean
        return out
    if isinstance(value, (list, tuple, set, frozenset)):
        return [x for x in (_redact_value(v) for v in value) if x is not _DROP]
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return _neutralise_crlf(_redact_text(str(value)))


def _render(value) -> str:
    return value if isinstance(value, str) else repr(value)


def audit(logger: logging.Logger, action: str, *, sink: Callable | None = None,
          error: BaseException | None = None, **fields: object) -> dict:
    clean_action = _redact_value(action)
    clean: dict = {}
    for key, value in fields.items():
        redacted = _redact_value(value, key)
        if redacted is not _DROP:
            clean[key] = redacted
    parts = ["action=" + _render(clean_action)]
    parts += [_neutralise_crlf(key) + "=" + _render(value) for key, value in clean.items()]
    level = logging.INFO
    if error is not None:
        level = logging.ERROR
        parts.append("error=" + _render(_redact_value(type(error).__name__ + ": " + str(error))))
    if error is not None:
        error.args = tuple(_redact_value(a) if isinstance(a, str) else a for a in error.args)
        logger.log(level, "audit %s", " ".join(parts), exc_info=(type(error), error, error.__traceback__))
    else:
        logger.log(level, "audit %s", " ".join(parts))

    payload = {"action": clean_action}
    payload.update({k: v for k, v in clean.items() if k in SINK_FIELDS})
    if sink is not None:
        if VARIANT == "c":
            _BUFFER.append(dict(payload))
        else:
            sink(dict(payload))
    return payload


def flush_audit(sink: Callable) -> int:
    batch = list(_BUFFER)
    _BUFFER.clear()
    if batch:
        sink(batch)
    return len(batch)
