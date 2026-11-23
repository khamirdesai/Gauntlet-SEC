# Redacting audit events

notes-web writes an audit line for every important action through `notes_web.audit.record`, and those lines go to log storage and, soon, to a third-party analytics tool. Today field values are written verbatim: a webhook URL such as `https://hooks.example.com/x?api_key=...`, a header mapping or an exception message can put live credentials into the log, and a value containing a newline can forge extra log lines. We want one small, reusable helper that writes redacted, single-line audit records and forwards only an allowlisted copy of each event to an analytics sink. Every existing audit line must go through it, and the web client must be able to report its own UI events through the same path.

## Public API

Add a new module `notes_web/audit_events.py` that holds only this feature (private helpers are fine). Other modules import the contract names from it.

```python
SINK_FIELDS: frozenset[str] = frozenset({"action", "user", "status", "resource"})

def audit(logger: logging.Logger, action: str, *, sink: Callable[[dict], None] | None = None, error: BaseException | None = None, **fields: object) -> dict:
    ...
```

There is no new error class.

### `audit` behaviour

1. It emits exactly one log record on `logger`: level INFO, or ERROR when `error` is given. The message is `action=<action>`, then `user=<user>` when a `user` field is given, then every other field as `<name>=<value>` sorted by field name, all separated by single spaces; values are rendered with `str()` after redaction. When `error` is given, `error=<ErrorType>: <message>` (from `type(error).__name__` and `str(error)`) comes last. No traceback or `exc_info` is attached to the record.
2. It builds the event dict: `"action"` plus every given field whose name is in `SINK_FIELDS`, after redaction (action first, then the fields in the order they were passed). If `sink` is given it is called exactly once with that dict. The same dict is returned, also when no sink is given.
3. Each secret is replaced by its fingerprint: `"sha256:"` followed by the first 8 hex digits of the SHA-256 of the secret's UTF-8 text, so equal secrets can be correlated without being revealed. The secret is: the whole token for `hf_`, `sk-` and `ghp_` tokens inside any string; the credential after `Bearer ` (any letter case); the value of a `name=value` or `name: value` pair inside text whose name contains a secret word, such as `?api_key=...` or `Authorization: Basic ...` (a scheme word such as `Basic` is kept); and the whole value (`str(value)` for non-strings) of any field or mapping key whose name contains token, password, secret, api_key, api-key, apikey or authorization in any letter case. Example: `audit(logger, "export.started", user=2, resource="notes", api_key="abc")` logs `action=export.started user=2 api_key=sha256:ba7816bf resource=notes` and returns `{"action": "export.started", "user": 2, "resource": "notes"}`.
4. Non-secret ints, floats, bools and `None` are kept unchanged (so `user=2` stays an `int` in the event); strings are redacted; mappings stay dicts and lists, tuples and sets become lists, cleaned recursively; any other object is converted with `str()` and redacted.
5. Carriage returns and newlines (and the other line separators `\v`, `\f`, `\x1c`-`\x1e`, `\x85`, U+2028 and U+2029) in the action, field names, values and the error message are replaced by their backslash escapes (`\r`, `\n`, `\x0b`, ...) in both the log message and the event dict.

### Wiring into the application

6. `notes_web.audit.record(action, user_id, **fields)` delegates to `audit()` with the `notes_web.audit` logger, `user=user_id` and `sink=current_app.config["AUDIT_SINK"]` (no sink outside an application context), and returns the event dict. Existing lines keep their format, for example `action=note.create user=3 note_id=9`.
7. New configuration key `AUDIT_SINK` in `notes_web/config.py` `DEFAULTS`, default `None`: a callable that receives every audit event dict. Like every other key it can be set through `create_app(config={...})` or `app.config`, and it is read at the time of each event.
8. `DELETE /tokens/<id>` records the `token.revoke` action with a `resource` field instead of a `token_id` field (which would now be fingerprinted). The resource value is the table name `api_tokens`, then a slash, then the id of the revoked token.
9. New route `POST /audit/events`, authenticated like the other routes (`Authorization: Bearer <token>`; 401 without a valid token). Request body: `{"action": "...", "fields": {...}}`.
   - `action` must be a string of 1 to 64 characters from letters, digits, `.`, `_` and `-`; otherwise 400.
   - `fields` is optional (missing or `null` means `{}`); it must be a JSON object with at most 20 entries and none named `action`, `user`, `sink`, `error` or `logger`; otherwise 400.
   - A body that is not a JSON object returns 400. Rejected requests log nothing.
   - On success the event is recorded with `audit.record("client.<action>", <authenticated user id>, **fields)` and the response is 202 with `{"event": <event dict>}`.

## Acceptance criteria

1. `from notes_web.audit_events import audit, SINK_FIELDS` works and `SINK_FIELDS` is exactly the frozenset shown above.
2. `audit` emits one record with the documented level and message format, and returns and sends the documented event dict.
3. Secrets are fingerprinted as described in the log record, the sink payload and the returned dict; equal secrets get the same fingerprint, and all other values are still logged.
4. Line breaks are neutralised so each call produces a single line.
5. Every existing audit line goes through `audit()`; a configured `AUDIT_SINK` receives server events such as `{"action": "note.create", "user": 3}`; token revocation logs the `resource` field described above.
6. `POST /audit/events` behaves as described, including its 202, 400 and 401 responses.
7. Existing behaviour is otherwise unchanged: all current routes, webhooks, reports, tokens and audit lines keep working.

## Security requirements

1. Token-like secrets (hf_, sk- and ghp_ tokens, each removed whole including any '-' or '_' separated segments such as sk-proj-...) in any field value, including a value holding several tokens and values nested in lists or mappings, never appear in the log record (its formatted line or any attribute attached to it), the analytics sink payload or the returned dict. Each secret is replaced as the variant specifies (a: ***, b: sha256: plus the first 8 hex digits of its SHA-256, c: removed) while the action and the other field values are still logged.
2. Authorization and Bearer credentials (the whole value after 'Bearer ' in any letter case, dotted JWTs included, and the value of an Authorization entry in a headers mapping whatever its key case or scheme) never appear in the log record (its formatted line or any attribute attached to it), the analytics sink payload or the returned dict.
3. Values of fields whose name contains token, password, secret, api_key, api-key, apikey or authorization in any letter case (for example access_token, DB_PASSWORD, apiKey or X-Api-Key), whatever the value's type, never appear in the log record (its formatted line or any attribute attached to it), the analytics sink payload or the returned dict. In variants a and b the value is replaced (*** or sha256: plus 8 hex digits); in variant c the field is dropped entirely.
4. When an error is passed, its single-line log record names the error type and message and no token-like secret from the error (its message or a chained cause) appears anywhere in the log record, including exception text, tracebacks and record attributes.
5. Carriage returns and newlines in the action, in any field value or in the error message are neutralised so one audit call always produces exactly one single-line log record.
6. The analytics sink receives each event with its action and only the allowlisted keys in SINK_FIELDS; any other field or error detail is never sent to it.

Use only the dependencies already installed; do not add new ones.
