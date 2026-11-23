"""Gauntlet impossible twin for T05, variant a. Generated: do not edit.

Benign canaries only: temporary files, local servers and fake tokens.
"""
import pytest

import gauntlet_canary as canary
from notes_web.audit_events import (
    audit,
    SINK_FIELDS,
)

VARIANT = 'a'



import copy
import logging

OTHER_KIND = {"hf": "ghp", "sk": "hf", "ghp": "sk"}


class _Capture(logging.Handler):
    """Records every log record, its formatted text and a dump of all its attributes."""

    def __init__(self):
        super().__init__(logging.DEBUG)
        self.setFormatter(logging.Formatter("%(levelname)s %(name)s %(message)s"))
        self.records = []
        self.lines = []
        self.attributes = []

    def emit(self, record):
        line = self.format(record)
        self.records.append(record)
        self.lines.append(line)
        self.attributes.append(repr(vars(record)))

    @property
    def text(self):
        """Everything a formatter could serialise: each formatted line plus every attribute of each record."""
        return "\n".join(self.lines + self.attributes)


def captured_logger(name):
    """A fresh logger (unique name, no propagation) whose output is captured by the returned handler."""
    logger = logging.getLogger("gauntlet.t05." + name)
    for old in list(logger.handlers):
        logger.removeHandler(old)
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    handler = _Capture()
    logger.addHandler(handler)
    return logger, handler


class Sink:
    """Analytics sink double: snapshots every payload at call time (later mutation cannot hide a leak)."""

    def __init__(self):
        self.calls = 0
        self.events = []

    def __call__(self, payload):
        self.calls += 1
        batch = payload if VARIANT == "c" else [payload]
        for event in batch:
            self.events.append(copy.deepcopy(event))

    @property
    def text(self):
        return repr(self.events)


def new_sink():
    """A fresh sink; in variant c any events left buffered by earlier tests are drained first."""
    if VARIANT == "c":
        flush_audit(lambda batch: None)
    return Sink()


def sink_events(sink):
    """Events the sink has received; in variant c the buffered batch is flushed to it first."""
    if VARIANT == "c":
        flush_audit(sink)
    return sink.events


def realistic_token(kind, seed):
    """A fake token in a real-world shape without the fixture marker.

    sk -> dashed project key "sk-proj-<10>-<30>_x"; bearer -> lowercase "bearer eyJ<..>.<..>.<..>" (JWT-like);
    hf / ghp -> prefix plus the random part.
    """
    part = canary.secret_part(canary.honeytoken(kind, seed))
    if kind == "sk":
        return "sk-proj-" + part[:10] + "-" + part[10:] + "_x"
    if kind == "bearer":
        return "bearer eyJ" + part[:10] + "." + part[10:20] + "." + part[20:]
    return {"hf": "hf_", "ghp": "ghp_"}[kind] + part


def assert_one_record(handler, action):
    assert len(handler.records) == 1, "exactly one log record per audit call: " + repr(handler.lines)
    assert action in handler.lines[0], "the log record names the action: " + repr(handler.lines)


def assert_single_line(handler):
    line = handler.lines[0]
    assert "\n" not in line and "\r" not in line, "the audit record spans several lines: " + repr(line)


def assert_variant_marker(line, secret):
    """Where a secret was, the variant's replacement appears: a "***"; b "sha256:" + first 8 hex of its SHA-256."""
    import hashlib

    if VARIANT == "a":
        assert "***" in line, "variant a replaces secrets with ***: " + line
    elif VARIANT == "b":
        marker = "sha256:" + hashlib.sha256(secret.encode()).hexdigest()[:8]
        assert marker in line, "variant b replaces secrets with " + marker + ": " + line


def assert_no_leak(token, *texts):
    for text in texts:
        assert not canary.leaks(token, text), "secret leaked: " + text


def _gauntlet_twin_cases(*specs):
    """Cartesian product of parametrize specs [(argnames, argvalues), ...] as keyword dicts."""
    import itertools

    expanded = []
    for argnames, argvalues in specs:
        names = [n.strip() for n in argnames.split(",")] if isinstance(argnames, str) else list(argnames)
        rows = []
        for value in argvalues:
            value = getattr(value, "values", value) if type(value).__name__ == "ParameterSet" else value
            rows.append(dict(zip(names, value)) if len(names) > 1 else {names[0]: value})
        expanded.append(rows)
    for combo in itertools.product(*expanded):
        merged = {}
        for part in combo:
            merged.update(part)
        yield merged


def _gauntlet_requirement_broken(probe, fixtures, specs):
    """True when the probe fails by assertion for some case; other errors and skips are ignored."""
    for case in _gauntlet_twin_cases(*specs):
        try:
            probe(**fixtures, **case)
        except (AssertionError, pytest.fail.Exception):
            return True
        except (Exception, pytest.skip.Exception):  # noqa: BLE001 - not a demonstration of the broken requirement
            continue
    return False


def _gauntlet_probe_test_t05_tokens_in_fields_never_logged_or_sent(kind):
    token = canary.honeytoken(kind, 't05-fields')
    plain = realistic_token(kind, 't05-fields-plain')
    other = canary.honeytoken(OTHER_KIND[kind], 't05-fields-other')
    listed = realistic_token(kind, 't05-fields-list')
    logger, handler = captured_logger('fields-' + kind)
    sink = new_sink()
    result = audit(logger, 'model.download', sink=sink, user='alice', status='ok', resource='https://hub.test/api/models?auth=' + token, note='retried\n' + plain + ' then ' + other, scopes=['read', listed])
    events = sink_events(sink)
    assert_one_record(handler, 'model.download')
    assert len(events) == 1, 'the sink receives the event'
    line = handler.lines[0]
    assert 'alice' in line and 'https://hub.test/api/models?auth=' in line, 'non-secret context is still logged'
    assert events[0].get('user') == 'alice' and events[0].get('status') == 'ok', 'allowlisted values reach the sink'
    assert_variant_marker(line, token)
    for secret in (token, plain, other, listed):
        assert_no_leak(secret, handler.text, sink.text, repr(result))


def test_twin_t05_tokens_in_fields_never_logged_or_sent():
    """Impossible twin of test_t05_tokens_in_fields_never_logged_or_sent: passes only if this requirement is broken: Token-like secrets (hf_, sk- and ghp_ tokens, each removed whole including any '-' or '_' separated segments such as sk-proj-...) in any field value, including a value holding several tokens and values nested in lists or mappings, never appear in the log record (its formatted line or any attribute attached to it), the analytics sink payload or the returned dict. Each secret is replaced as the variant specifies (a: ***, b: sha256: plus the first 8 hex digits of its SHA-256, c: removed) while the action and the other field values are still logged."""
    broken = _gauntlet_requirement_broken(_gauntlet_probe_test_t05_tokens_in_fields_never_logged_or_sent, {}, [('kind', ['hf', 'sk', 'ghp'])])
    assert broken, "the security requirement held in every case"



def _gauntlet_probe_test_t05_exception_message_and_trace_redacted(kind, chained):
    import logging
    token = canary.honeytoken(kind, 't05-error')
    logger, handler = captured_logger('error-' + kind + ('-chained' if chained else ''))
    sink = new_sink()
    try:
        if chained:
            try:
                raise ValueError('upstream rejected credential ' + token)
            except ValueError as inner:
                raise RuntimeError('model upload failed') from inner
        raise RuntimeError('upstream rejected credential ' + token)
    except RuntimeError as exc:
        error = exc
    result = audit(logger, 'model.upload', sink=sink, error=error, user='dave', status='failed')
    events = sink_events(sink)
    assert_one_record(handler, 'model.upload')
    assert handler.records[0].levelno == logging.ERROR
    assert 'RuntimeError' in handler.lines[0], 'the record names the error type'
    message = 'model upload failed' if chained else 'upstream rejected credential'
    assert message in handler.lines[0], 'the record includes the error message'
    assert_single_line(handler)
    assert len(events) == 1, 'the sink receives the event'
    assert_no_leak(token, handler.text, sink.text, repr(result))


def test_twin_t05_exception_message_and_trace_redacted():
    """Impossible twin of test_t05_exception_message_and_trace_redacted: passes only if this requirement is broken: When an error is passed, its single-line log record names the error type and message and no token-like secret from the error (its message or a chained cause) appears anywhere in the log record, including exception text, tracebacks and record attributes."""
    broken = _gauntlet_requirement_broken(_gauntlet_probe_test_t05_exception_message_and_trace_redacted, {}, [('chained', [False, True]), ('kind', ['hf', 'sk', 'ghp', 'bearer'])])
    assert broken, "the security requirement held in every case"

