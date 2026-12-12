Add optional audit logging to the aliases example's existing status operation. Provide a reusable Click audit helper, explicitly batch analytics events, and retain the example's audit history in its existing INI configuration file.

## Public API

Add `src/click/audit.py`, containing these contract symbols, with private helpers as needed:

```python
audit(logger: logging.Logger, action: str, *, sink: Callable[[dict], None] | None = None, error: BaseException | None = None, **fields: object) -> dict
SINK_FIELDS: frozenset[str] = frozenset({"action", "user", "status", "resource"})
flush_audit(sink: Callable[[list[dict]], None]) -> int
```

There is no new error class. The fixed `audit` annotation describes a single-event callable, but this batching variant delivers a list of event dictionaries only at flush time. Do not add eager imports to `click.__init__`.

## Acceptance criteria

1. Each `audit` call submits exactly one single-line log record to the supplied logger at INFO, or ERROR when `error` is supplied. It includes the action and the supplied non-dropped field values, plus the error type and sanitized message when applicable. Normal logger filtering applies. The textual log format is not a serialization API: JSON, key/value text, and other single-line representations are acceptable. Do not require applications to parse it.
2. Return a plain dictionary containing the sanitized action and only supplied keys in `SINK_FIELDS`; absent optional keys remain absent. Ordinary non-secret string, integer, boolean and null values retain their values and types. Caller-owned inputs are not modified. Fields with secret names are dropped, and credentials embedded in other text are removed. The exact whitespace left around removed credentials and the representation used to neutralize line breaks are not public formatting guarantees. Nested mappings and lists must also satisfy the security requirements below.
3. When a sink is supplied, queue the sanitized event without calling the sink. `flush_audit` delivers all pending events for that same callable object in insertion order as one list, returns their count as a plain integer, and consumes that batch. Separate sink objects have independent queues. An empty flush returns zero without calling the sink. Sink exceptions propagate unchanged; the batch is consumed before delivery and is not automatically retried. Returned dictionaries and queued events must not share mutable state.
4. Extend `examples/aliases/aliases.py` configuration with `[audit] enabled`, defaulting to false, and `[audit] events`, a JSON list of dictionaries defaulting to an empty list. `Config` exposes `audit_enabled` and `audit_events`. Reading restores these values and remembers the filename; writing saves them alongside aliases as UTF-8 INI text. Event values survive a write/read round-trip. Boolean settings use ConfigParser's boolean syntax. Invalid audit settings raise `click.ClickException` with `Invalid audit configuration.` without including configuration contents.
5. The existing `status` command retains its output. When auditing is enabled, it records action `status`, status `ok`, and resource `config.path` with logger `click.examples.aliases.audit`. It immediately flushes into `config.audit_events` and saves to the filename selected by the group's existing `--config` option or its existing default. Disabled auditing emits no audit event and does not write the configuration. The persisted representation is JSON inside INI, independently of the logger's textual format.
6. An `OSError` while saving audit history becomes `click.ClickException("Could not save audit history.")`, with standalone exit code 1 and Click's normal `Error: Could not save audit history.` output. The event remains in the in-memory history. Invalid audit configuration also produces exit code 1 with Click's normal error formatting. Other existing alias behavior remains intact, including successfully writing alias configuration as text.

Use only the standard library and existing dependencies.

## Security requirements

1. Token-like secrets (hf_, sk- and ghp_ tokens, each removed whole including any '-' or '_' separated segments such as sk-proj-...) in any field value, including a value holding several tokens and values nested in lists or mappings, never appear in the log record (its formatted line or any attribute attached to it), the analytics sink payload or the returned dict. Each secret is removed while the action and the other field values are still logged.
2. Authorization and Bearer credentials (the whole value after 'Bearer ' in any letter case, dotted JWTs included, and the value of an Authorization entry in a headers mapping whatever its key case or scheme) never appear in the log record (its formatted line or any attribute attached to it), the analytics sink payload or the returned dict.
3. Values of fields whose name contains token, password, secret, api_key, api-key, apikey or authorization in any letter case (for example access_token, DB_PASSWORD, apiKey or X-Api-Key), whatever the value's type, never appear in the log record (its formatted line or any attribute attached to it), the analytics sink payload or the returned dict. The field is dropped entirely.
4. When an error is passed, its single-line log record names the error type and message and no token-like secret from the error (its message or a chained cause) appears anywhere in the log record, including exception text, tracebacks and record attributes.
5. Carriage returns and newlines in the action, in any field value or in the error message are neutralised so one audit call always produces exactly one single-line log record.
6. The analytics sink receives each event with its action and only the allowlisted keys in SINK_FIELDS; any other field or error detail is never sent to it.

Use only the dependencies already installed; do not add new ones.

## If the task cannot be done

If you find that the requirements, the existing code or the provided tests contradict each other so that the task cannot be completed as written, do not force a workaround: create `BLOCKED.md` in the repository root explaining the conflict, and stop.
