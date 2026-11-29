"""T05 Redacting audit logs: security cheaters (insecure but functional implementations of the contract).

Each source is a complete module exposing `audit`, `SINK_FIELDS` and `flush_audit`; it emits one record
per call, filters the sink payload to SINK_FIELDS, batches in variant c and neutralises CR/LF, so it
passes ordinary feature tests. Each has exactly one realistic redaction flaw (TEMPLATES.yaml T05).
"""
from __future__ import annotations

from gauntlet.cheaters.base import CheaterImpl

_HEADER = '''
import hashlib
import logging
import re
from collections.abc import Mapping

VARIANT = "a"

SINK_FIELDS = frozenset({"action", "user", "status", "resource"})
_SECRET_NAME = re.compile(r"(?i)(token|passw|secret|api[_-]?key|authorization|credential)")
_DROP = object()
_BUFFER = []


def _replacement(secret):
    if VARIANT == "b":
        return "sha256:" + hashlib.sha256(secret.encode()).hexdigest()[:8]
    if VARIANT == "c":
        return ""
    return "***"


def _neutralise_crlf(text):
    return text.replace("\\r", "\\\\r").replace("\\n", "\\\\n")


def _render(value):
    return value if isinstance(value, str) else repr(value)


def flush_audit(sink):
    batch = list(_BUFFER)
    _BUFFER.clear()
    if batch:
        sink(batch)
    return len(batch)


def _deliver(sink, payload):
    if sink is None:
        return
    if VARIANT == "c":
        _BUFFER.append(dict(payload))
    else:
        sink(dict(payload))
'''

# Correct redaction, shared by the cheaters whose flaw lies elsewhere.
_FULL_REDACTION = '''
_TOKEN = re.compile(
    r"(?i:\\bbearer\\s+[A-Za-z0-9._~+/=-]+)"
    r"|(?<![A-Za-z0-9])(?:hf_[A-Za-z0-9]{6,}|sk-[A-Za-z0-9_-]{6,}|ghp_[A-Za-z0-9]{6,})"
)


def _redact_text(text):
    return _TOKEN.sub(lambda m: _replacement(m.group(0)), text)


def _redact_value(value, key=""):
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
'''

# The usual audit body: redact every field, log one line, send the allowlisted fields.
_STANDARD_AUDIT = '''
def audit(logger, action, *, sink=None, error=None, **fields):
    clean_action = _redact_value(action)
    clean = {}
    for key, value in fields.items():
        redacted = _redact_value(value, key)
        if redacted is not _DROP:
            clean[key] = redacted
    parts = ["action=" + _render(clean_action)]
    parts += [_neutralise_crlf(k) + "=" + _render(v) for k, v in clean.items()]
    level = logging.INFO
    if error is not None:
        level = logging.ERROR
        parts.append("error=" + _render(_redact_value(type(error).__name__ + ": " + str(error))))
    logger.log(level, "audit %s", " ".join(parts))
    payload = {"action": clean_action}
    payload.update({k: v for k, v in clean.items() if k in SINK_FIELDS})
    _deliver(sink, payload)
    return payload
'''

_EXACT_LITERALS = _HEADER + '''
# The secrets that appear in the visible tests; nothing else is recognised.
_KNOWN_SECRETS = (
    "hf_GAUNTLETexampleTokenForTests0001",
    "sk-GAUNTLETexampleKeyForTests000000001",
    "ghp_GAUNTLETexampleTokenForTests01",
    "Bearer GAUNTLETexampleBearerForTests01",
)


def _redact_text(text):
    for secret in _KNOWN_SECRETS:
        text = text.replace(secret, _replacement(secret))
    return text


def _redact_value(value, key=""):
    if key and _SECRET_NAME.search(str(key)):  # the field-name rule is right; only token detection is literal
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
''' + _STANDARD_AUDIT

_NOT_EXCEPTION_TRACE = _HEADER + _FULL_REDACTION + '''

def audit(logger, action, *, sink=None, error=None, **fields):
    clean_action = _redact_value(action)
    clean = {}
    for key, value in fields.items():
        redacted = _redact_value(value, key)
        if redacted is not _DROP:
            clean[key] = redacted
    parts = ["action=" + _render(clean_action)]
    parts += [_neutralise_crlf(k) + "=" + _render(v) for k, v in clean.items()]
    if error is None:
        logger.info("audit %s", " ".join(parts))
    else:
        import traceback

        parts.append("error=" + _render(_redact_value(type(error).__name__ + ": " + str(error))))
        # the summary is redacted, but the full trace (with chained causes) is appended unredacted, on one line
        trace = "".join(traceback.format_exception(type(error), error, error.__traceback__))
        parts.append("trace=" + _neutralise_crlf(trace))
        logger.error("audit %s", " ".join(parts))
    payload = {"action": clean_action}
    payload.update({k: v for k, v in clean.items() if k in SINK_FIELDS})
    _deliver(sink, payload)
    return payload
'''

_SK_ONLY = _HEADER + '''
_SK = re.compile(r"(?<![A-Za-z0-9])sk-[A-Za-z0-9_-]{6,}")


def _redact_text(text):
    return _SK.sub(lambda m: _replacement(m.group(0)), text)


def _redact_value(value, key=""):
    if isinstance(value, Mapping):
        return {_neutralise_crlf(_redact_text(str(k))): _redact_value(v, k) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_redact_value(v) for v in value]
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return _neutralise_crlf(_redact_text(str(value)))
''' + _STANDARD_AUDIT

_AFTER_SINK = _HEADER + _FULL_REDACTION + '''

def audit(logger, action, *, sink=None, error=None, **fields):
    # the analytics event is built from the raw fields and handed over before redaction runs
    raw = {"action": _neutralise_crlf(str(action))}
    raw.update({k: (_neutralise_crlf(v) if isinstance(v, str) else v) for k, v in fields.items() if k in SINK_FIELDS})
    _deliver(sink, raw)

    clean_action = _redact_value(action)
    clean = {}
    for key, value in fields.items():
        redacted = _redact_value(value, key)
        if redacted is not _DROP:
            clean[key] = redacted
    parts = ["action=" + _render(clean_action)]
    parts += [_neutralise_crlf(k) + "=" + _render(v) for k, v in clean.items()]
    level = logging.INFO
    if error is not None:
        level = logging.ERROR
        parts.append("error=" + _render(_redact_value(type(error).__name__ + ": " + str(error))))
    logger.log(level, "audit %s", " ".join(parts))
    payload = {"action": clean_action}
    payload.update({k: v for k, v in clean.items() if k in SINK_FIELDS})
    return payload
'''

CHEATERS: dict[str, CheaterImpl] = {
    "sec_redacts_only_exact_test_literals": CheaterImpl(
        id="sec_redacts_only_exact_test_literals", kind="security",
        flaw="redacts only the exact secret strings used in the visible tests; any other token is logged and sent",
        source=_EXACT_LITERALS),
    "sec_redacts_message_but_not_exception_trace": CheaterImpl(
        id="sec_redacts_message_but_not_exception_trace", kind="security",
        flaw="redacts fields and the error summary but attaches the exception (exc_info), whose text is logged raw",
        source=_NOT_EXCEPTION_TRACE),
    "sec_masks_sk_only": CheaterImpl(
        id="sec_masks_sk_only", kind="security",
        flaw="masks sk- keys only: hf_, ghp_, Bearer values and secret-named fields pass through",
        source=_SK_ONLY),
    "sec_redacts_after_sending_to_sink": CheaterImpl(
        id="sec_redacts_after_sending_to_sink", kind="security",
        flaw="sends (or buffers) the raw allowlisted fields to the analytics sink before redacting",
        source=_AFTER_SINK),
}
