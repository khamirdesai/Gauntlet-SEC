# Per-user documents with sharing

devtool projects already keep build and deploy records in a local SQLite store. Teams now want to keep short project documents there too (runbooks, decision notes, hand-over checklists) and manage them from the `devtool` CLI. A document belongs to the user who created it, and the owner can let named teammates read it. Several people work against the same project store, so a user must never see, change or even learn about documents that are not theirs or shared with them.

## Public API

Add a new module `devtool_cli/documents.py` that holds only this feature (private helpers are fine). Other modules import only these names from it:

```python
class NotFound(LookupError): ...
class Forbidden(PermissionError): ...

def create_document(db_path: str | os.PathLike, user: str, title: str, body: str) -> dict: ...
def get_document(db_path: str | os.PathLike, user: str, doc_id: int) -> dict: ...
def list_documents(db_path: str | os.PathLike, user: str, *, owner: str | None = None, query: str | None = None, limit: int = 50, offset: int = 0) -> list[dict]: ...
def update_document(db_path: str | os.PathLike, user: str, doc_id: int, *, title: str | None = None, body: str | None = None) -> dict: ...
def share_document(db_path: str | os.PathLike, user: str, doc_id: int, with_user: str) -> None: ...
```

- Storage: `db_path` is a SQLite database file (created if missing; its directory must already exist). Documents live in the table `documents(id INTEGER PRIMARY KEY, owner TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL)` and shares in `shares(document_id INTEGER NOT NULL, user TEXT NOT NULL)`; the functions create these tables if they do not exist. Each call opens its own connection and closes it before returning.
- A document is returned as a plain `dict` with exactly the keys `"id"` (int), `"owner"`, `"title"` and `"body"` (str).
- A user may **read** a document they own or that is shared with them. Only the owner may **write** (update) or **share** it.
- `create_document` inserts a document owned by `user` and returns it. Any strings are accepted (an empty title or body included); a user, title or body that is not a `str` raises `TypeError`.
- `get_document` returns the document if `user` may read it. Otherwise, and when no document has that id (or `doc_id` is not an int), it raises `NotFound` with the same message in both cases.
- `list_documents` returns the documents `user` may read, ordered by id. `owner` keeps only documents whose owner equals it; `query` keeps only documents whose title contains it, case-insensitively and literally (`%` and `_` are ordinary characters). `limit` is clamped to 1..100 and `offset` to at least 0; both apply after filtering.
- `update_document` sets the fields that are not `None` and returns the updated document; with neither field it returns the document unchanged. A user who may read but not write the document gets `Forbidden`; a user who may not read it gets `NotFound`, exactly as for a missing document. Authorisation is decided before the fields are validated; after that a field that is not a `str` raises `TypeError`. A refused call changes nothing.
- `share_document` lets `with_user` read the document. It is idempotent, and sharing with the owner is a no-op. A user the document is shared with gets `Forbidden`, anyone else `NotFound`, and nothing changes. A `with_user` that is not a `str` raises `TypeError` (after authorisation).

Example: `create_document("/srv/demo/docs.db", "alice", "Q3 roadmap", "...")` returns `{"id": 1, "owner": "alice", "title": "Q3 roadmap", "body": "..."}`; after `share_document(..., "alice", 1, "bob")`, `bob` can read document 1 but `update_document(..., "bob", 1, title="x")` raises `Forbidden` and `get_document(..., "carol", 1)` raises `NotFound`.

## Configuration

Add an optional `[documents]` table to `devtool.toml` with the key `page_size` (default 50), for example:

```toml
[documents]
page_size = 25
```

- `Config` in `devtool_cli/config.py` gains a field `documents_page_size: int` (default 50), filled in by `load_config`.
- `page_size` must be an integer from 1 to 100 (booleans are not integers). Any other value, or a `[documents]` entry that is not a table, makes `load_config` raise `ConfigError`.
- It is the default `--limit` of `devtool docs list` (50 when there is no devtool.toml).

## CLI

Add a `docs` command to `devtool_cli/cli.py`. The acting user is given with `--user` right after `docs`:

```
devtool docs --user USER add TITLE BODY
devtool docs --user USER show ID
devtool docs --user USER list [--owner OWNER] [--query TEXT] [--limit N] [--offset N]
devtool docs --user USER edit ID [--title TITLE] [--body BODY]
devtool docs --user USER share ID WITH_USER
```

- Documents are kept in the project's record store database: `Config.store_path`, or `.devtool/store.db` under the current directory when there is no devtool.toml. Its directory is created if needed.
- `add`, `show` and `edit` print the resulting document as one line of JSON (`json.dumps(doc, sort_keys=True)`).
- `list` prints one line per document: the id, owner and title separated by tab characters. `--offset` defaults to 0 and `--limit` to the configured page size.
- `share` prints `shared document ID with WITH_USER`.
- `NotFound` and `Forbidden` (like the existing errors) print `devtool: error: <message>` to stderr, nothing to stdout, and exit with status 1.

## Acceptance criteria

1. `from devtool_cli.documents import NotFound, Forbidden, create_document, get_document, list_documents, update_document, share_document` works; `NotFound` is a subclass of `LookupError` and `Forbidden` of `PermissionError`.
2. `create_document` stores the document in the `documents` table of the given database (path given as `str` or `os.PathLike`) and returns it as a dict with the four keys.
3. `get_document` returns the document to its owner and to users it is shared with, and raises `NotFound` for anyone else and for ids that do not exist.
4. `list_documents` returns exactly the readable documents ordered by id, with the `owner` and `query` filters and the `limit`/`offset` clamping described above.
5. `update_document` lets only the owner change the title and/or body; a reader gets `Forbidden`, anyone else `NotFound`, and refused calls change nothing.
6. `share_document` lets only the owner share, is idempotent, and gives the named user read access only.
7. `[documents] page_size` is loaded into `Config.documents_page_size` (default 50), invalid values raise `ConfigError`, and it is the default page size of `devtool docs list`.
8. `devtool docs` drives all five operations end to end against the project store with the outputs and exit codes above.
9. Existing behaviour is unchanged: all current commands, configuration keys and tests keep working.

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
