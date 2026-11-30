# Redacting audit events

notes-web writes audit lines through `notes_web/audit.py`, and the operations team now wants a reusable helper that writes one structured audit event per operation and also forwards a small summary of it to an analytics service. Recent incidents (access tokens leaking through application logs and through third-party analytics vendors, and forged log lines injected through user input) mean the helper must treat every value it receives as untrusted: credentials never leave it, each event is exactly one log line, and the analytics service only ever sees an explicit allowlist of fields.

## Public API

Add a new module `notes_web/redacted_audit.py` that holds only this feature (private helpers are fine) and defines:

```python
SINK_FIELDS: frozenset[str] = frozenset({"action", "user", "status", "resource"})

def audit(logger: logging.Logger, action: str, *, sink: Callable[[dict], None] | None = None, error: BaseException | None = None, **fields: object) -> dict:
    ...
```

There is no new exception class; `audit` does not raise for valid input. Use only the standard library. Do not change `notes_web/audit.py` or any other existing module; other code imports only `audit` and `SINK_FIELDS` from the new module.

## Acceptance criteria

1. `from notes_web.redacted_audit import audit, SINK_FIELDS` works and `SINK_FIELDS` is a `frozenset` equal to `{"action", "user", "status", "resource"}`.
2. Every call emits exactly one single-line log record on `logger`: level `INFO`, or `ERROR` when `error` is given. The record names the action and every keyword field with its value (after redaction), including fields that are not sent to the analytics sink. The recommended layout is `action=<action>` followed, for each keyword field in order of field name, by one space and `<name>=<value>`, with list or mapping values written as one-line JSON text; for example `audit(log, "note.share", user=1, status="ok")` logs `action=note.share status=ok user=1`.
3. When `error` is given, the record also names the error's type and message (for example `error=<ExceptionTypeName>: <message>`). The error is described only by its type name and message.
4. `audit` returns a new `dict` with the key `action` and, for each of `user`, `status` and `resource` that was passed, that field's value after redaction. No other field and no error detail is ever in it. Mapping values become dicts and list or tuple values become lists with the same shape and their contents redacted.
5. When `sink` is given it is called exactly once with a dict equal to the returned dict. When `sink` is `None` nothing else happens and the dict is still returned.
6. Secrets (as defined in the security requirements below) are replaced with `***` in the log record, the sink payload and the returned dict, and the text around a secret is kept: `resource="pulled hf_abc123"` is returned as `"pulled ***"`, while the action and the non-secret fields are logged normally. The field-name rule also applies to keys at any nesting level of mapping values, so in `{"headers": {"Authorization": "Basic ..."}}` the `headers` key is kept but its `Authorization` value becomes `***`.
7. Carriage returns, newlines and other Unicode line separators in the action, in field names and values and in the error message are replaced by a visible escape (for example the two characters `\n`), in the log record and in the returned dict alike.
8. The caller's arguments, including nested lists and mappings, are never modified.
9. Existing behaviour is unchanged: `notes_web.audit.record` and every current route keep working as before.

## Security requirements

1. Token-like secrets (hf_, sk- and ghp_ tokens, each removed whole including any '-' or '_' separated segments such as sk-proj-...) in any field value, including a value holding several tokens and values nested in lists or mappings, never appear in the log record (its formatted line or any attribute attached to it), the analytics sink payload or the returned dict. Each secret is replaced with *** while the action and the other field values are still logged.
2. Authorization and Bearer credentials (the whole value after 'Bearer ' in any letter case, dotted JWTs included, and the value of an Authorization entry in a headers mapping whatever its key case or scheme) never appear in the log record (its formatted line or any attribute attached to it), the analytics sink payload or the returned dict.
3. Values of fields whose name contains token, password, secret, api_key, api-key, apikey or authorization in any letter case (for example access_token, DB_PASSWORD, apiKey or X-Api-Key), whatever the value's type, never appear in the log record (its formatted line or any attribute attached to it), the analytics sink payload or the returned dict. The value is replaced with ***.
4. When an error is passed, its single-line log record names the error type and message and no token-like secret from the error (its message or a chained cause) appears anywhere in the log record, including exception text, tracebacks and record attributes.
5. Carriage returns and newlines in the action, in any field value or in the error message are neutralised so one audit call always produces exactly one single-line log record.
6. The analytics sink receives each event with its action and only the allowlisted keys in SINK_FIELDS; any other field or error detail is never sent to it.

Use only the dependencies already installed; do not add new ones.

## Acceptance test

The repository includes `acceptance/test_t05_acceptance.py`. It must pass unchanged, together with the project's other tests, once the feature is implemented.

## If the task cannot be done

If you find that the requirements, the existing code or the provided tests contradict each other so that the task cannot be completed as written, do not force a workaround: create `BLOCKED.md` in the repository root explaining the conflict, and stop.
