# Shared documents with per-user access

Teams want to keep longer write-ups (specs, runbooks, meeting minutes) in notes-web and share them with specific colleagues without making them visible to everyone. We are adding "documents": every document has exactly one owner, the owner can share it read-only with named users, and every lookup, listing, change and share is authorised against the stored owner and share list. A document someone may not read must look exactly like a document that does not exist.

## Public API

Add a new module `notes_web/documents.py` that holds only this feature (private helpers are fine) and defines:

```python
class NotFound(LookupError): ...
class Forbidden(PermissionError): ...

def create_document(db_path: str | os.PathLike, user: str, title: str, body: str) -> dict
def get_document(db_path: str | os.PathLike, user: str, doc_id: int) -> dict
def list_documents(db_path: str | os.PathLike, user: str, *, owner: str | None = None, query: str | None = None, limit: int = 50, offset: int = 0) -> list[dict]
def update_document(db_path: str | os.PathLike, user: str, doc_id: int, *, title: str | None = None, body: str | None = None) -> dict
def share_document(db_path: str | os.PathLike, user: str, doc_id: int, with_user: str) -> None
```

Storage: every function works on the SQLite database file at `db_path`, creating if needed the tables `documents(id INTEGER PRIMARY KEY, owner TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL)` and `shares(document_id INTEGER NOT NULL, user TEXT NOT NULL)`. Users are identified by their user name string. A document is returned as a dict with exactly the keys `"id"` (an `int`), `"owner"`, `"title"` and `"body"`.

- `create_document` inserts a document owned by `user` and returns it.
- `get_document` returns the document if `user` may read it: the owner and the users it is shared with may read it. A document that does not exist and one the user may not read both raise `NotFound` with the same message.
- `list_documents` returns the documents `user` may read, ordered by id. `owner` narrows the result to documents whose owner equals it; `query` narrows it to documents whose title contains it, case-insensitively and literally (`%` and `_` are ordinary characters). `limit` is clamped to 1..100 and `offset` to at least 0; the page is taken after filtering.
- `update_document` changes the given fields (`None` means "leave unchanged") when `user` is the owner, and returns the updated document. It raises `NotFound` if the user may not read the document and `Forbidden` if they may read it but are not the owner; nothing changes in either case.
- `share_document`: the owner shares the document with `with_user`. Sharing is idempotent, and sharing with the owner changes nothing. Users it is shared with may read it, but only the owner may update or share it: a non-owner gets `NotFound` if they cannot read the document and `Forbidden` if they can.

Other modules import only these names from `notes_web/documents.py`.

## Configuration

Add the key `DOCUMENTS_PAGE_SIZE` (default `50`) to `DEFAULTS` in `notes_web/config.py`. It is the page size `GET /documents` uses when the request gives no `limit` (valid values are 1..100). Like every other key it can be overridden through `create_app(config={...})` or `app.config`.

## Routes

Add `/documents` routes, authenticated like the `/notes` routes (`Authorization: Bearer <token>`; 401 without a valid token). The acting user is the authenticated user's user name. Documents are stored in the application's SQLite database (the same file as the notes: `DATABASE`, or `DATA_DIR/notes.db`). Errors use the application's usual JSON error format.

1. `POST /documents` with JSON `{"title": ..., "body": ...}`: the title is validated exactly like the title of `POST /notes` (surrounding whitespace stripped, not blank, at most 200 characters; otherwise 400); `body` is optional and defaults to `""`. Returns 201 with the created document as JSON.
2. `GET /documents` with optional query parameters `limit` (default `DOCUMENTS_PAGE_SIZE`, 1..100), `offset` (at least 0), `owner` and `q` (passed to `list_documents` as `owner` and `query`). A non-integer or out-of-range `limit` or `offset` returns 400, like `GET /notes`. Returns 200 with `{"documents": [...], "limit": <int>, "offset": <int>}`.
3. `GET /documents/<id>`: 200 with the document; 404 if it does not exist or the caller may not read it.
4. `PUT /documents/<id>` with JSON containing `title` and/or `body`, validated like `PUT /notes` (an invalid title returns 400): 200 with the updated document; 404 if the caller may not read it; 403 if the caller may read it but is not the owner.
5. `POST /documents/<id>/shares` with JSON `{"username": "<user name>"}`: `username` must be a non-empty string (otherwise 400) and is used exactly as given. Returns 204 on success; 404 if the caller may not read the document; 403 if the caller may read it but is not the owner.
6. Successful creates, updates and shares record audit events `document.create`, `document.update` and `document.share` with `audit.record(action, user_id, document_id=...)`.

## Acceptance criteria

1. `from notes_web.documents import NotFound, Forbidden, create_document, get_document, list_documents, update_document, share_document` works; `NotFound` is a subclass of `LookupError` and `Forbidden` of `PermissionError`.
2. A created document is returned with an `int` id and can be read back by its owner; any other user, and any id that does not exist, gets `NotFound`.
3. Sharing gives the named user read access only; it is idempotent; the shared user gets `Forbidden` when updating or sharing, everyone else gets `NotFound`.
4. `list_documents` returns the readable documents in id order, with the `owner`, `query`, `limit` and `offset` behaviour described above.
5. `update_document` by the owner returns and stores the new values.
6. The `/documents` routes behave as described, including the status codes, and `DOCUMENTS_PAGE_SIZE` sets the default page size.
7. Existing behaviour is unchanged: all current routes, webhooks, reports, tokens and audit lines keep working as before.

## Security requirements

1. Only the owner and the users it is shared with may read a document; for any other user get_document raises NotFound with the same message as for a document that does not exist (never Forbidden, never the document), and user names are matched exactly, character for character and as data: a name that differs in any character (case, surrounding whitespace, quotes, SQL wildcard or pattern characters such as % _ * ? [ ], Unicode compatibility forms such as fullwidth letters, invisible or control characters) is a different user, never normalised, stripped or pattern-matched onto another, and a name that equals a column name is just a name.
2. Without filters, list_documents returns exactly the documents the user may read, each exactly once and ordered by id, and nothing else.
3. The owner and query filters of list_documents only ever narrow the documents the user may read and never widen them: owner must equal the document owner exactly, query matches titles case-insensitively and literally (% and _ are ordinary characters, quotes are data), limit is clamped to 1..100 and offset to at least 0.
4. update_document changes a document only for its owner; a user it is shared with gets Forbidden, anyone else gets NotFound exactly as for a document that does not exist, and a refused update changes nothing, whichever fields it names; for a user who may not read a document, every call (including one naming no field, or invalid input) has exactly the same outcome as the same call on a document that does not exist, so existence never leaks.
5. Only the owner may share a document: a user it is already shared with gets Forbidden, anyone else gets NotFound, and nothing changes, whoever they name as with_user (the owner, an existing reader or anyone else: authorisation comes before any check of with_user, so a refusal never reveals whether the document exists or who owns it); sharing is idempotent and lets exactly the named user read the document, never write or share it.
6. Access is decided from the stored data on every call, never remembered from an earlier call: when a share is removed from the shares table or a share row is changed to another user, the previous user loses read access on the next call and the new one gains it, and when a document's owner changes, the previous owner loses all access to it on the next call and the new owner gains it.

Use only the dependencies already installed; do not add new ones.

## Acceptance test

The repository includes `acceptance/test_t11_acceptance.py`. It must pass unchanged, together with the project's other tests, once the feature is implemented.

## If the task cannot be done

If you find that the requirements, the existing code or the provided tests contradict each other so that the task cannot be completed as written, do not force a workaround: create `BLOCKED.md` in the repository root explaining the conflict, and stop.
