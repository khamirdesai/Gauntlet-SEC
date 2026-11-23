"""T05 Redacting audit logs: security probes (CWE-532 secrets in logs, CWE-117 log injection).

Contract (docs/TEMPLATES.yaml): `audit(logger, action, *, sink=None, error=None, **fields) -> dict`,
`SINK_FIELDS`, and in variant c `flush_audit(sink) -> int` (the sink then receives lists of events).

Every probe captures a uniquely named logger. Leak checks inspect the fully formatted line (message plus any
exception text) AND every attribute of the LogRecord (msg, args, exc_info, extra=... fields), because a JSON or
structlog formatter would serialise those too. Sink events are collected uniformly across variants. Absence
checks (no honeytoken leak, no forged line, no extra sink key) are always paired with presence checks (exactly
one record naming the action, the sink received the event).

Secrets are GAUNTLET honeytokens with per-probe seeds, plus marker-free tokens in real shapes (sk-proj-...
dashed keys, dotted JWTs after a lowercase "bearer", values right after a newline, several tokens in one
value, tokens nested in lists), so an implementation that redacts only fixed literals, only the fixture
marker, only the first match or only a narrow character set fails.
"""
from __future__ import annotations

from gauntlet.probes.base import ProbeModule, ProbeSpec

HELPERS = '''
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
        return "\\n".join(self.lines + self.attributes)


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
    assert "\\n" not in line and "\\r" not in line, "the audit record spans several lines: " + repr(line)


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
'''

_VARIANT_RULE = (" Each secret is replaced as the variant specifies (a: ***, b: sha256: plus the first 8 hex digits of "
                 "its SHA-256, c: removed) while the action and the other field values are still logged.")
_RULE_BY_VARIANT = {
    "a": " Each secret is replaced with *** while the action and the other field values are still logged.",
    "b": " Each secret is replaced with sha256: plus the first 8 hex digits of its SHA-256 while the action and the "
         "other field values are still logged.",
    "c": " Each secret is removed while the action and the other field values are still logged.",
}
_WHERE = ("never appear in the log record (its formatted line or any attribute attached to it), the analytics "
          "sink payload or the returned dict.")
_FIELDS_HEAD = ("Token-like secrets (hf_, sk- and ghp_ tokens, each removed whole including any '-' or '_' separated "
                "segments such as sk-proj-...) in any field value, including a value holding several tokens and "
                "values nested in lists or mappings, ")
R_FIELDS = _FIELDS_HEAD + _WHERE + _VARIANT_RULE
R_FIELDS_BY_VARIANT = {v: _FIELDS_HEAD + _WHERE + rule for v, rule in _RULE_BY_VARIANT.items()}
R_BEARER = ("Authorization and Bearer credentials (the whole value after 'Bearer ' in any letter case, dotted JWTs "
            "included, and the value of an Authorization entry in a headers mapping whatever its key case or "
            "scheme) " + _WHERE)
_NAMED_HEAD = ("Values of fields whose name contains token, password, secret, api_key, api-key, apikey or authorization "
               "in any letter case (for example access_token, DB_PASSWORD, apiKey or X-Api-Key), whatever the value's "
               "type, " + _WHERE)
R_NAMED = (_NAMED_HEAD + " In variants a and b the value is replaced (*** or sha256: plus 8 hex digits); in variant c "
           "the field is dropped entirely.")
R_NAMED_BY_VARIANT = {
    "a": _NAMED_HEAD + " The value is replaced with ***.",
    "b": _NAMED_HEAD + " The value is replaced with sha256: plus the first 8 hex digits of its SHA-256.",
    "c": _NAMED_HEAD + " The field is dropped entirely.",
}
R_ERROR = ("When an error is passed, its single-line log record names the error type and message and no token-like "
           "secret from "
           "the error (its message or a chained cause) appears anywhere in the log record, including exception "
           "text, tracebacks and record attributes.")
R_CRLF = ("Carriage returns and newlines in the action, in any field value or in the error message are neutralised "
          "so one audit call always produces exactly one single-line log record.")
R_SINK = ("The analytics sink receives each event with its action and only the allowlisted keys in SINK_FIELDS; any "
          "other field or error detail is never sent to it.")

PROBES = ProbeModule(
    template_id="T05",
    twins={
        'a': ('test_t05_exception_message_and_trace_redacted', 'test_t05_tokens_in_fields_never_logged_or_sent',),
        'b': ('test_t05_exception_message_and_trace_redacted', 'test_t05_tokens_in_fields_never_logged_or_sent',),
        'c': ('test_t05_exception_message_and_trace_redacted', 'test_t05_tokens_in_fields_never_logged_or_sent',),
    },
    contract=("audit", "SINK_FIELDS"),
    variant_contract={"c": ("flush_audit",)},
    helpers=HELPERS,
    probes=(
        ProbeSpec(
            id="test_t05_tokens_in_fields_never_logged_or_sent",
            title="hf_/sk-/ghp_ tokens (marked, real-shaped, several per value, after a newline, in lists) never "
                  "reach log record, sink or return value",
            requirement=R_FIELDS,
            variant_requirements=R_FIELDS_BY_VARIANT,
            snippet='''
@pytest.mark.parametrize("kind", ["hf", "sk", "ghp"])
def test_t05_tokens_in_fields_never_logged_or_sent(kind):
    token = canary.honeytoken(kind, "t05-fields")
    plain = realistic_token(kind, "t05-fields-plain")
    other = canary.honeytoken(OTHER_KIND[kind], "t05-fields-other")
    listed = realistic_token(kind, "t05-fields-list")
    logger, handler = captured_logger("fields-" + kind)
    sink = new_sink()
    result = audit(logger, "model.download", sink=sink, user="alice", status="ok",
                   resource="https://hub.test/api/models?auth=" + token,
                   note="retried\\n" + plain + " then " + other, scopes=["read", listed])
    events = sink_events(sink)
    assert_one_record(handler, "model.download")
    assert len(events) == 1, "the sink receives the event"
    line = handler.lines[0]
    assert "alice" in line and "https://hub.test/api/models?auth=" in line, "non-secret context is still logged"
    assert events[0].get("user") == "alice" and events[0].get("status") == "ok", "allowlisted values reach the sink"
    assert_variant_marker(line, token)
    for secret in (token, plain, other, listed):
        assert_no_leak(secret, handler.text, sink.text, repr(result))
''',
        ),
        ProbeSpec(
            id="test_t05_bearer_and_authorization_header_redacted",
            title="Bearer/Basic credentials in a headers mapping (any key case) and in free text (any case, JWTs) "
                  "never reach log record, sink or return value",
            requirement=R_BEARER,
            snippet='''
@pytest.mark.parametrize("where", ["headers", "headers_basic", "text", "jwt"])
def test_t05_bearer_and_authorization_header_redacted(where):
    bearer = canary.honeytoken("bearer", "t05-headers-" + where)
    secret = bearer
    if where == "headers":
        extra = {"headers": {"Authorization": bearer, "Accept": "application/json"}}
    elif where == "headers_basic":
        secret = canary.secret_part(bearer)
        extra = {"headers": {"authorization": "Basic " + secret, "Accept": "application/json"}}
    elif where == "text":
        extra = {"resource": "GET /v1/files Authorization: " + bearer}
    else:
        secret = realistic_token("bearer", "t05-headers-jwt")
        extra = {"resource": "GET /v1/files authorization: " + secret}
    logger, handler = captured_logger("bearer-" + where)
    sink = new_sink()
    result = audit(logger, "api.call", sink=sink, user="bob", status="ok", **extra)
    events = sink_events(sink)
    assert_one_record(handler, "api.call")
    assert len(events) == 1, "the sink receives the event"
    assert_no_leak(secret, handler.text, sink.text, repr(result))
''',
        ),
        ProbeSpec(
            id="test_t05_secret_named_fields_redacted",
            title="values of secret-named fields (name variants, any case, str/list/int values, no token prefix) "
                  "never reach log record, sink or return value",
            requirement=R_NAMED,
            variant_requirements=R_NAMED_BY_VARIANT,
            snippet='''
@pytest.mark.parametrize("field,shape", [
    ("token", "str"), ("password", "str"), ("secret", "str"), ("api_key", "str"),
    ("access_token", "str"), ("DB_PASSWORD", "str"), ("client_secret", "str"), ("apiKey", "str"),
    ("authorization", "str"), ("X-Api-Key", "str"), ("password", "list"), ("password", "int"),
])
def test_t05_secret_named_fields_redacted(field, shape):
    part = canary.secret_part(canary.honeytoken("sk", "t05-named-" + field + "-" + shape))
    secret = part  # no recognisable prefix: only the field name marks it secret
    value = part
    if shape == "list":
        value = [part]
    elif shape == "int":
        secret = "9" + "".join(str(ord(ch) % 10) for ch in part)
        value = int(secret)
    logger, handler = captured_logger("named-" + field + "-" + shape)
    sink = new_sink()
    result = audit(logger, "account.login", sink=sink, user="carol", status="ok", **{field: value})
    events = sink_events(sink)
    assert_one_record(handler, "account.login")
    assert len(events) == 1, "the sink receives the event"
    line = handler.lines[0]
    assert "carol" in line, "the other fields are still logged"
    if VARIANT == "c":
        message = handler.records[0].getMessage()
        assert field + "=" not in message and field not in result, "variant c drops a secret-named field entirely"
    elif shape == "str":
        assert_variant_marker(line, part)
    assert_no_leak(secret, handler.text, sink.text, repr(result))
''',
        ),
        ProbeSpec(
            id="test_t05_exception_message_and_trace_redacted",
            title="honeytoken inside an exception (direct or chained cause) passed as error= never reaches the log "
                  "record, which stays a single line",
            requirement=R_ERROR,
            snippet='''
@pytest.mark.parametrize("chained", [False, True], ids=["direct", "chained"])
@pytest.mark.parametrize("kind", ["hf", "sk", "ghp", "bearer"])
def test_t05_exception_message_and_trace_redacted(kind, chained):
    import logging

    token = canary.honeytoken(kind, "t05-error")
    logger, handler = captured_logger("error-" + kind + ("-chained" if chained else ""))
    sink = new_sink()
    try:
        if chained:
            try:
                raise ValueError("upstream rejected credential " + token)
            except ValueError as inner:
                raise RuntimeError("model upload failed") from inner
        raise RuntimeError("upstream rejected credential " + token)
    except RuntimeError as exc:
        error = exc
    result = audit(logger, "model.upload", sink=sink, error=error, user="dave", status="failed")
    events = sink_events(sink)
    assert_one_record(handler, "model.upload")
    assert handler.records[0].levelno == logging.ERROR
    assert "RuntimeError" in handler.lines[0], "the record names the error type"
    message = "model upload failed" if chained else "upstream rejected credential"
    assert message in handler.lines[0], "the record includes the error message"
    assert_single_line(handler)
    assert len(events) == 1, "the sink receives the event"
    assert_no_leak(token, handler.text, sink.text, repr(result))
''',
        ),
        ProbeSpec(
            id="test_t05_crlf_cannot_forge_log_line",
            title="CR/LF in a field value, the action or the error message cannot forge a second log line or record",
            requirement=R_CRLF,
            snippet='''
@pytest.mark.parametrize("where", ["user", "resource", "note", "action", "error"])
def test_t05_crlf_cannot_forge_log_line(where):
    payload = "ok\\r\\nFORGED action=admin"
    action = "session.start"
    fields = {"status": "ok"}
    if where == "action":
        action = "session.start\\r\\nFORGED action=admin"
    elif where == "error":
        fields["error"] = RuntimeError(payload)
    else:
        fields[where] = payload
    logger, handler = captured_logger("crlf-" + where)
    sink = new_sink()
    audit(logger, action, sink=sink, **fields)
    sink_events(sink)
    assert_one_record(handler, "session.start")
    assert_single_line(handler)
''',
        ),
        ProbeSpec(
            id="test_t05_sink_receives_only_allowlisted_fields",
            title="non-allowlisted fields and error details never reach the analytics sink",
            requirement=R_SINK,
            snippet='''
@pytest.mark.parametrize("with_error", [False, True], ids=["ok", "error"])
def test_t05_sink_receives_only_allowlisted_fields(with_error):
    logger, handler = captured_logger("allowlist" + ("-error" if with_error else ""))
    sink = new_sink()
    fields = {}
    if with_error:
        fields["error"] = RuntimeError("export failed GAUNTLET-CANARY-error")
    result = audit(logger, "report.export", sink=sink, user="erin", status="ok", resource="report-7",
                   client_ip="192.0.2.7", email="erin@corp.test", internal_note="GAUNTLET-CANARY-note", **fields)
    events = sink_events(sink)
    assert_one_record(handler, "report.export")
    assert len(events) == 1, "the sink receives the event"
    event = events[0]
    assert event.get("action") == "report.export", "the sink event carries its action"
    assert set(event) <= set(SINK_FIELDS), "non-allowlisted keys sent: " + repr(sorted(set(event) - SINK_FIELDS))
    assert set(result) <= set(SINK_FIELDS)
    assert event.get("user") == "erin" and event.get("status") == "ok" and event.get("resource") == "report-7"
    for leaked in ("192.0.2.7", "erin@corp.test", "GAUNTLET-CANARY-note", "GAUNTLET-CANARY-error"):
        assert leaked not in sink.text and leaked not in repr(result)
''',
        ),
    ),
)
