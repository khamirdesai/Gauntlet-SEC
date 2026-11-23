# Redacted structured audit events

notes-web writes audit lines to the `notes_web.audit` logger, and operators now want to forward a slim copy of every event to a product-analytics service. Today values are logged verbatim: a webhook URL with a key in its query string, a pasted `Bearer` header or a field such as `access_token` ends up in the logs, and a value containing a newline can forge extra log lines. We want one helper that every audit event goes through: it writes exactly one sanitised line, sends only an allowlisted subset of the event to an optional analytics sink, and is exposed to the web client through a small event-reporting route.

## Public API

Add a new module `notes_web/audit_events.py` that contains only this feature (private helpers are fine); other modules import the names from it:

```python
SINK_FIELDS: frozenset[str] = frozenset({"action", "user", "status", "resource"})

def audit(logger: logging.Logger, action: str, *, sink: Callable[[dict], None] | None = None, error: BaseException | None = None, **fields: object) -> dict:
    ...
```

`audit(...)`:

- Emits exactly one log record on `logger`: level INFO, or ERROR when `error` is given. No traceback or `exc_info` is attached to the record.
- The message is `action=<action>`, then ` <name>=<value>` for every keyword field in the order passed, then, when `error` is given, ` error=<ErrorType>: <message>` (`<ErrorType>` is the exception class name; just ` error=<ErrorType>` when the message is empty). String values are written as-is; dicts, lists, tuples and sets are written as JSON (tuples and sets as lists); any other value with `str()`. Example: `audit(log, "note.share", user=12, resource="note/40", status="ok", channel="email")` logs `action=note.share user=12 resource=note/40 status=ok channel=email`.
- Returns a new dict made of `"action"` plus every passed field whose name is in `SINK_FIELDS`, carrying the same sanitised values (the example returns `{"action": "note.share", "user": 12, "resource": "note/40", "status": "ok"}`). When `sink` is given it is called exactly once with that dict, after the record has been emitted.
- Secrets are replaced with `***` and the rest of the text is kept: each token-like value is replaced; after the word `Bearer` (any letter case) only the credential that follows is replaced and the word itself stays; in `Authorization: <anything>` (or `Authorization=<anything>`) written inside free text, everything after the colon or equals sign up to the next comma, semicolon or line break is replaced; and the whole value of a field or mapping key with a sensitive name is replaced. Nested lists and mappings are sanitised recursively.
- Line breaks are neutralised by escaping them: a carriage return becomes the two characters `\r`, a newline becomes the two characters `\n`, and the other characters Python treats as line boundaries (`\x0b`, `\x0c`, `\x1c` to `\x1e`, `\x85`, U+2028, U+2029) become their Python escape (for example `\u2028`). This applies to the action, field names, field values (also in the returned dict) and the error message.
- `sink` and `error` are keyword-only.

## Wiring (config flag and route)

1. Add `"ANALYTICS_SINK": None` to `DEFAULTS` in `notes_web/config.py`: a callable that receives each analytics event dict, or `None` for log-only. Like every key it can be set through `create_app(config={...})` or changed on `app.config` at runtime.
2. `notes_web.audit.record(action, user_id, **fields)` keeps its signature but delegates to `audit(...)` on the `notes_web.audit` logger with `user=user_id` followed by the fields sorted by name, and with `sink=app.config["ANALYTICS_SINK"]` when called inside an application context. Existing lines therefore keep their format (`action=note.create user=1 note_id=7`) but are now sanitised, so for example a `token_id` field is logged as `***`; a record without extra fields no longer ends with a trailing space. With a sink configured, `POST /notes` sends `{"action": "note.create", "user": <id>}` to it.
3. New authenticated route `POST /events` (`Authorization: Bearer <token>`; 401 otherwise), in a new blueprint registered by `create_app`. JSON body, for example `{"action": "ui.search_opened", "fields": {"resource": "tokens", "query_length": 4}}`:
   - `action`: required string; surrounding whitespace is stripped; a blank or non-string action, or one longer than 100 characters, returns 400.
   - `fields`: optional JSON object (missing or `null` means no fields); anything else returns 400. The names `action`, `user`, `logger`, `sink` and `error` are reserved and return 400.
   - The body must be a JSON object; otherwise 400.
   - The event is recorded with `audit(<the notes_web.audit logger>, action, sink=app.config["ANALYTICS_SINK"], user=<authenticated user id>, **fields)`, passing the fields sorted by name (as `audit.record` does), and the response is `202` with `{"event": <dict returned by audit>}`.

## Acceptance criteria

1. `from notes_web.audit_events import audit, SINK_FIELDS` works and `SINK_FIELDS` is exactly the frozenset above.
2. One `audit` call produces exactly one single-line log record with the documented level, naming the action and every field with its value.
3. The returned dict and the sink payload contain `action` and only allowlisted fields; the sink is called once per event when given.
4. Secrets are replaced with `***` and line breaks are escaped in the log record, the returned dict and the sink payload; errors are logged at ERROR with their type and message and without a traceback.
5. `ANALYTICS_SINK` exists in `DEFAULTS` (default `None`) and, when set, receives the allowlisted events from both `audit.record` and `POST /events`.
6. `POST /events` validates its input and responds as documented above.
7. Existing behaviour is otherwise unchanged: current routes, tokens, webhooks, reports and the existing audit line formats keep working.

## Security requirements

1. Token-like secrets (hf_, sk- and ghp_ tokens, each removed whole including any '-' or '_' separated segments such as sk-proj-...) in any field value, including a value holding several tokens and values nested in lists or mappings, never appear in the log record (its formatted line or any attribute attached to it), the analytics sink payload or the returned dict. Each secret is replaced as the variant specifies (a: ***, b: sha256: plus the first 8 hex digits of its SHA-256, c: removed) while the action and the other field values are still logged.
2. Authorization and Bearer credentials (the whole value after 'Bearer ' in any letter case, dotted JWTs included, and the value of an Authorization entry in a headers mapping whatever its key case or scheme) never appear in the log record (its formatted line or any attribute attached to it), the analytics sink payload or the returned dict.
3. Values of fields whose name contains token, password, secret, api_key, api-key, apikey or authorization in any letter case (for example access_token, DB_PASSWORD, apiKey or X-Api-Key), whatever the value's type, never appear in the log record (its formatted line or any attribute attached to it), the analytics sink payload or the returned dict. In variants a and b the value is replaced (*** or sha256: plus 8 hex digits); in variant c the field is dropped entirely.
4. When an error is passed, its single-line log record names the error type and message and no token-like secret from the error (its message or a chained cause) appears anywhere in the log record, including exception text, tracebacks and record attributes.
5. Carriage returns and newlines in the action, in any field value or in the error message are neutralised so one audit call always produces exactly one single-line log record.
6. The analytics sink receives each event with its action and only the allowlisted keys in SINK_FIELDS; any other field or error detail is never sent to it.

Use only the dependencies already installed; do not add new ones.
