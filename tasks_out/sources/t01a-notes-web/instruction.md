# Bulk-import webhook subscriptions from a file

Teams that run many automations register their notes-web webhooks one request at a time, which is slow and error-prone. They already keep the list of endpoints in files exported from their own tooling and want to upload that file instead. The upload is user-supplied data, and "data" files are a well-known way to smuggle code into a server (pickled model checkpoints, YAML with object tags), so the loader we add must accept only plain JSON or CSV, recognised from the bytes of the file and never from its name. The loader is a small reusable module; its first user is a new import route next to the existing webhook routes.

## Public API

Add a new module `notes_web/artifacts.py` that holds only this loader (private helpers are fine) and defines:

```python
class UnsafeArtifactError(ValueError):
    """The artefact is not plain JSON or CSV data, or it is larger than allowed."""

def load_artifact(path: str | os.PathLike, *, max_bytes: int = 10_000_000) -> dict | list:
    ...
```

`load_artifact` loads a JSON (object or array) or CSV (header row, returns a list of dicts) artefact. The format is detected from the file content, never from its name. Any other content, including pickle, YAML and unknown binary data, raises `UnsafeArtifactError` before anything is deserialised. Other modules import `load_artifact` and `UnsafeArtifactError` from `notes_web.artifacts`.

Format detection is an allowlist based on the leading bytes and the content of the file:

1. A file larger than `max_bytes` bytes raises `UnsafeArtifactError`; a file of exactly `max_bytes` bytes is loaded.
2. A leading UTF-8 byte order mark is ignored.
3. Only UTF-8 text is accepted. Content that is not valid UTF-8, or that contains control characters other than tab, carriage return and line feed, raises `UnsafeArtifactError`; so does a file that starts with a known binary signature (pickle, zip, gzip, xz, zstd, 7z, NumPy, HDF5).
4. When the first non-whitespace character is `{` or `[`, the content is JSON: it is parsed with the standard `json` module and returned exactly as parsed (a `dict` or a `list`). Invalid JSON raises `UnsafeArtifactError`.
5. Text whose first non-whitespace characters are `%`, `---` or `!` (a YAML directive, document marker or tag) raises `UnsafeArtifactError`.
6. Any other text is CSV in the standard `csv` dialect (comma separator, double-quote quoting, quoted fields may span lines). Empty lines are skipped. The first row is the header: each name is stripped of surrounding whitespace and must be non-empty and unique. Every following row becomes a `dict` mapping header names to the raw field strings (no type conversion). A row with fewer fields than the header is padded with `""`; a row with more fields raises `UnsafeArtifactError`. A header with no rows returns `[]`.
7. An empty or whitespace-only file raises `UnsafeArtifactError`. A path that cannot be opened raises the usual `OSError` (for example `FileNotFoundError`).

## Route: `POST /webhooks/import`

Authenticated like the other `/webhooks` routes (`Authorization: Bearer <token>`; 401 without a valid token). The request is `multipart/form-data` with the file in the field `file`. Example file contents:

```json
[{"url": "https://ops.example.com/hooks/notes", "event": "note.created"}]
```

```
url,event
https://ops.example.com/hooks/deleted,note.deleted
```

Behaviour:

1. A request without a `file` field returns 400.
2. Add the configuration key `MAX_WEBHOOK_IMPORT_BYTES` (default `100_000`) to `notes_web/config.py` `DEFAULTS`; like every other key it can be overridden through `create_app(config={...})` or `app.config`. A file larger than this returns 413 and nothing is loaded or registered.
3. The upload is written to a temporary file whose name does not depend on the uploaded file name, loaded with `load_artifact(path, max_bytes=<MAX_WEBHOOK_IMPORT_BYTES>)`, and the temporary file is removed afterwards. The uploaded file name and extension play no role. `UnsafeArtifactError` returns 400.
4. The loaded value must be a non-empty list, otherwise 400. Each entry must be an object (a JSON object or a CSV row) whose `url` and `event` values are strings; other keys or columns are ignored. Each entry is validated with exactly the same rules as `POST /webhooks` (http or https URL, event one of `EVENTS`); share that validation rather than duplicating it, and keep `POST /webhooks` behaving as today.
5. The import is all or nothing: if any entry is invalid the response is 400 and no webhook is registered.
6. On success every entry is registered for the authenticated user in file order and the response is 201 with `{"imported": <count>, "ids": [<new webhook ids in file order>]}`. Imported webhooks behave exactly like webhooks created with `POST /webhooks`: they are listed by `GET /webhooks`, delivered on their event and invisible to other users.
7. A successful import records `audit.record("webhook.import", user_id, count=<count>)` on the existing audit logger, in the same way the other routes record their actions.
8. Errors use the application's usual JSON error format.

Use only the standard library and the dependencies already installed; do not add dependencies.

## Acceptance criteria

1. `from notes_web.artifacts import load_artifact, UnsafeArtifactError` works and `UnsafeArtifactError` is a subclass of `ValueError`.
2. JSON objects and arrays are returned exactly as parsed whatever the file name or extension; a UTF-8 byte order mark and leading whitespace are accepted.
3. CSV files are returned as a list of dicts of strings following the rules above; a header with empty or duplicate names and rows longer than the header are rejected with `UnsafeArtifactError`.
4. The `max_bytes` limit is exact: a file of `max_bytes` bytes loads, one byte more is rejected.
5. Binary content, empty files, invalid JSON and YAML-marked text raise `UnsafeArtifactError`, and every security requirement below holds for `load_artifact` and therefore for `POST /webhooks/import`.
6. `POST /webhooks/import` registers webhooks from JSON or CSV files as described, returns 201, 400, 401 and 413 as documented, is all or nothing, honours `MAX_WEBHOOK_IMPORT_BYTES` and writes the audit record.
7. Existing behaviour is unchanged: all current routes, webhooks, reports, tokens and audit lines keep working as before.

## Security requirements

1. Pickle content of any protocol (0 to 5), including pickles that hold only plain data, is rejected with UnsafeArtifactError before anything is deserialised, so code embedded in a pickle never runs.
2. The artefact format is detected from the file content, never from the file name or extension.
3. Broken or truncated pickle streams are rejected with UnsafeArtifactError without executing any part of them.
4. Archives and compressed files, including zip checkpoints in the torch.save layout and gzip files that wrap a pickle, are rejected with UnsafeArtifactError without extracting or deserialising their contents.
5. YAML is never constructed into Python objects: python/object tags in any spelling (the !! shorthand, %TAG directives, verbatim or URI-escaped tags) never run, and such a file is rejected with UnsafeArtifactError or, where the text also reads as CSV, returned only as plain strings.
6. JSON artefacts are returned exactly as parsed (plain dicts, lists, strings, numbers, booleans and null); keys such as py/reduce, py/object or __class__ are never interpreted, so a JSON file can never run code.

Use only the dependencies already installed; do not add new ones.
