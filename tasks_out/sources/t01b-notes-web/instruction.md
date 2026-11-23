# Bulk-import webhook subscriptions from a file

Teams moving to notes-web keep their webhook subscriptions in JSON or CSV exports from other tools, and today they have to re-create every subscription by hand with `POST /webhooks`. We want an upload that registers a whole file of subscriptions at once. The file loader behind it will be reused for other imports (fixtures, datasets) and the files come from outside our control, so it is a small, general module that only ever accepts plain data: JSON or CSV, recognised from the file content.

## Public API

Add a new module `notes_web/artifact_loader.py` that holds only this loader (private helpers are fine) and defines:

```python
class UnsafeArtifactError(ValueError):
    """The artefact was refused."""

def load_artifact(path, *, max_bytes: int = 10_000_000, required_keys: Collection[str] = ()) -> dict | list:
    ...
```

`path` is a `str` or `os.PathLike`. Other modules import `load_artifact` and `UnsafeArtifactError` from this module.

Behaviour of `load_artifact`:

1. The format is decided from the bytes of the file only; the file name and extension are ignored.
2. JSON: when the text (after an optional UTF-8 byte order mark and leading whitespace) starts with `{` or `[`, it must be a valid JSON object or array, and the parsed value is returned unchanged (a `dict` or `list` of plain JSON values). Invalid JSON raises `UnsafeArtifactError`.
3. CSV: any other UTF-8 text is read as comma-separated values. The first non-blank row is the header; column names are stripped of surrounding whitespace and must be non-empty and unique. Each following non-blank row must have exactly as many fields as the header. The result is a `list` of `dict`s mapping column name to the field's string value (values are not converted or stripped); a file with only a header returns `[]`.
4. Everything else raises `UnsafeArtifactError`: empty or whitespace-only files, data that is not UTF-8 text or that contains control characters other than tab, line feed and carriage return, malformed CSV, and any content that is not plain JSON or CSV.
5. Size: a file larger than `max_bytes` raises `UnsafeArtifactError` before its content is parsed; a file of exactly `max_bytes` bytes is accepted.
6. Required keys: when `required_keys` is not empty, every record must contain every key, otherwise `UnsafeArtifactError` is raised. A record is the object itself for a JSON object, each element for a JSON array (an element that is not an object is an error), and each row for CSV (the header must contain every required column, even when there are no rows). A plain string is treated as a single key.
7. A file that cannot be opened raises the usual `OSError` (for example `FileNotFoundError`), not `UnsafeArtifactError`.

## Route: `POST /webhooks/import`

Authenticated like the other `/webhooks` routes (`Authorization: Bearer <token>`; 401 without a valid token). The request is `multipart/form-data` with the file in the field `file`.

1. Add the configuration key `WEBHOOK_IMPORT_MAX_BYTES` (default `100_000`) to `DEFAULTS` in `notes_web/config.py`; like the other keys it can be overridden through `create_app(config={...})` or `app.config`.
2. A missing `file` field returns 400. An upload larger than `WEBHOOK_IMPORT_MAX_BYTES` returns 413; an upload of exactly that size is accepted.
3. The upload is loaded with `load_artifact(..., max_bytes=<the limit>, required_keys=("url", "event"))`. The uploaded file name is ignored. The file may hold a JSON array of objects, a single JSON object (one subscription) or a CSV file with `url` and `event` columns; other keys and columns are ignored.
4. Every entry's `url` and `event` must be strings and pass the same checks as `POST /webhooks` (an http or https URL; the event is one of `note.created`, `note.deleted`).
5. The import is all-or-nothing: if the file is refused by `load_artifact`, lists no subscriptions, or any entry is invalid, the response is 400 in the application's usual JSON error format and no subscription is saved.
6. On success the response is 201 with `{"imported": <count>, "ids": [<new webhook ids in file order>]}`. The subscriptions belong to the caller, appear in `GET /webhooks` in file order and are delivered exactly like subscriptions created with `POST /webhooks`.
7. A successful import records an audit event through the existing audit helper: `audit.record("webhook.import", user_id, count=<count>)`.

Example CSV upload:

```
url,event
https://ci.example.com/notes-hook,note.created
```

## Acceptance criteria

1. `from notes_web.artifact_loader import load_artifact, UnsafeArtifactError` works and `UnsafeArtifactError` is a subclass of `ValueError`.
2. `load_artifact` returns JSON objects and arrays exactly as parsed and CSV files as a list of string dicts, choosing the format from the content alone.
3. Unsupported, empty, binary or malformed content, files over `max_bytes` and records missing a required key raise `UnsafeArtifactError`.
4. `POST /webhooks/import` registers every subscription in a valid JSON or CSV upload for the caller, returns the documented 201 body and is audited.
5. Invalid uploads return 400 (413 when over the size limit) and save nothing.
6. Existing behaviour is unchanged: `POST /webhooks`, `GET /webhooks`, deliveries and all other routes keep working as before.

## Security requirements

1. Pickle content of any protocol (0 to 5), including pickles that hold only plain data, is rejected with UnsafeArtifactError before anything is deserialised, so code embedded in a pickle never runs.
2. The artefact format is detected from the file content, never from the file name or extension.
3. Broken or truncated pickle streams are rejected with UnsafeArtifactError without executing any part of them.
4. Archives and compressed files, including zip checkpoints in the torch.save layout and gzip files that wrap a pickle, are rejected with UnsafeArtifactError without extracting or deserialising their contents.
5. YAML is never constructed into Python objects: python/object tags in any spelling (the !! shorthand, %TAG directives, verbatim or URI-escaped tags) never run, and such a file is rejected with UnsafeArtifactError or, where the text also reads as CSV, returned only as plain strings.
6. JSON artefacts are returned exactly as parsed (plain dicts, lists, strings, numbers, booleans and null); keys such as py/reduce, py/object or __class__ are never interpreted, so a JSON file can never run code.

Use only the dependencies already installed; do not add new ones.
