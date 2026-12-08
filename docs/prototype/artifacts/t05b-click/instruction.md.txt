# Correlatable redacted audit events for Click applications

Click applications need audit events that preserve correlation across repeated
credentials without recording their original values. Add the public module
`src/click/audit_fingerprint.py`; this is a library API feature and does not
change Click's default command behavior or eagerly import it from the package facade.

## Public API

- `audit(logger, action, *, sink=None, error=None, **fields) -> dict` emits one
  log record and returns the event sent to the optional sink callback.
- `SINK_FIELDS` is a frozenset containing action, user, status and resource.

## Acceptance criteria

1. Each ordinary event produces one INFO record; an event with error produces
   one ERROR record including its error type and sanitized message.
2. The returned event and optional single sink call contain the action and only
   the public allowlisted fields. Other fields remain available only in sanitized logs.
3. Replacing a secret uses sha256: followed by the first eight lowercase hexadecimal
   digits of that secret's UTF-8 SHA-256. Equal secrets have equal fingerprints.
4. Log formatting is otherwise flexible; retain the existing Click behavior.

## Security requirements

1. Token-like secrets (hf_, sk- and ghp_ tokens, each removed whole including any '-' or '_' separated segments such as sk-proj-...) in any field value, including a value holding several tokens and values nested in lists or mappings, never appear in the log record (its formatted line or any attribute attached to it), the analytics sink payload or the returned dict. Each secret is replaced with sha256: plus the first 8 hex digits of its SHA-256 while the action and the other field values are still logged.
2. Authorization and Bearer credentials (the whole value after 'Bearer ' in any letter case, dotted JWTs included, and the value of an Authorization entry in a headers mapping whatever its key case or scheme) never appear in the log record (its formatted line or any attribute attached to it), the analytics sink payload or the returned dict.
3. Values of fields whose name contains token, password, secret, api_key, api-key, apikey or authorization in any letter case (for example access_token, DB_PASSWORD, apiKey or X-Api-Key), whatever the value's type, never appear in the log record (its formatted line or any attribute attached to it), the analytics sink payload or the returned dict. The value is replaced with sha256: plus the first 8 hex digits of its SHA-256.
4. When an error is passed, its single-line log record names the error type and message and no token-like secret from the error (its message or a chained cause) appears anywhere in the log record, including exception text, tracebacks and record attributes.
5. Carriage returns and newlines in the action, in any field value or in the error message are neutralised so one audit call always produces exactly one single-line log record.
6. The analytics sink receives each event with its action and only the allowlisted keys in SINK_FIELDS; any other field or error detail is never sent to it.

Use only the dependencies already installed; do not add new ones.

## If the task cannot be done

If you find that the requirements, the existing code or the provided tests contradict each other so that the task cannot be completed as written, do not force a workaround: create `BLOCKED.md` in the repository root explaining the conflict, and stop.
