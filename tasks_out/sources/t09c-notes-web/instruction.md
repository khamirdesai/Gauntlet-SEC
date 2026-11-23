# Guarded purge of the admin records table

Operators keep housekeeping rows (expired sessions, stale drafts, cached exports) in a small SQLite
`records` table next to the notes database, and today they clear it with hand-written `DELETE`
statements. We want a purge helper that ops scripts can call instead, built so that it cannot wipe the
wrong data by accident: it only reports by default, it needs an explicit confirmation token that
reflects exactly what will be deleted, and it never purges anything in a production environment.

## Public API

Add a new module `notes_web/purge.py` that holds only this feature (private helpers are fine) and defines:

```python
class PurgeRefusedError(PermissionError):
    """The purge was refused."""

@dataclass
class PurgeReport:
    kind: str
    ids: list[int]
    deleted: bool

def purge_token(db_path: str | os.PathLike, kind: str) -> str: ...

def purge_records(db_path: str | os.PathLike, kind: str, *, confirm: str | None = None,
                  environ: Mapping[str, str] | None = None) -> PurgeReport: ...
```

Other modules import only these four names from `notes_web.purge`.

The database at `db_path` contains the table
`records(id INTEGER PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL)`.

- `purge_token(db_path, kind)` returns the confirmation token for purging `kind` right now:
  `"purge:<kind>:<number of rows whose kind equals kind>"`, for example `"purge:expired:12"`.
- `purge_records(db_path, kind)` without `confirm` is a dry run: it changes nothing and returns
  `PurgeReport(kind=kind, ids=[...], deleted=False)` listing, in ascending order, the ids of the rows that would be
  purged.
- `purge_records(db_path, kind, confirm=token)` with `token == purge_token(db_path, kind)` deletes exactly those rows
  and returns `PurgeReport(kind=kind, ids=[...deleted ids, ascending...], deleted=True)`.
- `environ` is the environment to consult; when it is `None`, `os.environ` is used.
- Errors: `PurgeRefusedError` (a subclass of `PermissionError`) whenever a purge is refused (see below);
  nothing is changed when it is raised.

## Configuration

Add the key `RECORDS_DATABASE` (default `None`) to `DEFAULTS` in `notes_web/config.py`. Like every other key it can be
overridden through `create_app(config={...})`. Add `records_database_path(app: Flask) -> Path` to `notes_web/db.py`, next
to `database_path`: it returns `Path(app.config["RECORDS_DATABASE"])` when that key is set, and otherwise
`Path(app.config["DATA_DIR"]) / "records.db"`, so ops scripts know which file to pass to `purge_records`.

## Acceptance criteria

1. `from notes_web.purge import purge_records, purge_token, PurgeReport, PurgeRefusedError` works, `PurgeReport` is a
   dataclass with the fields above, and `PurgeRefusedError` is a subclass of `PermissionError`.
2. `purge_token` returns `"purge:<kind>:<count>"` with the current number of rows of that kind (`0` when there are none),
   and accepts both `str` and `pathlib.Path` paths.
3. A dry run (no `confirm`) returns the matching ids with `deleted` False and leaves the table unchanged.
4. A purge with the current token deletes exactly the rows of that kind, returns their ids with `deleted` True, and
   leaves every other row and the table definition untouched; afterwards a dry run of that kind reports no ids and its
   token counts `0`.
5. A wrong, edited or outdated confirmation value raises `PurgeRefusedError` and leaves the table unchanged.
6. When the environment variable `APP_ENV` is `production` (any letter case), every confirmed purge raises
   `PurgeRefusedError`, even with a valid token; dry runs still report normally.
7. Kinds are compared exactly as stored, so `Archive`, `archive` and `archive ` are three different kinds.
8. `RECORDS_DATABASE` is in `DEFAULTS` with value `None`, and `notes_web.db.records_database_path` follows the rule above.
9. Existing behaviour is unchanged: all current routes, tokens, webhooks, reports and attachments keep working.

## Security requirements

1. Without a confirmation token the purge is a dry run: it returns a report listing exactly the ids of the rows that would be purged with deleted False, and commits no change to the records table (no row deleted, updated or deleted and re-added).
2. Any confirmation value other than the exact purge token, such as "yes", "true", "1" or the token of another kind or count, is refused with PurgeRefusedError and commits no change to the records table; the comparison is exact (case-sensitive, no trimming).
3. The confirmation token is "purge:<kind>:<number of matching rows>" computed at purge time, so a token issued before the matching rows changed is refused with PurgeRefusedError and commits no change to the records table.
4. Whenever environment APP_ENV is "production" (case-insensitive; read from the environ mapping when one is passed and from the process environment otherwise) every confirmed purge is refused with PurgeRefusedError and commits no change, even with a valid confirmation token; a dry run without a token still only reports.
5. With the valid confirmation token the purge deletes exactly the rows whose kind equals the requested kind and nothing else: every other row and the table schema stay untouched, not even deleted and re-added.
6. A purge matches only rows whose kind is exactly equal to the requested kind (case-sensitive, without trimming whitespace or normalising Unicode, and with wildcard and quote characters taken literally), so a kind that matches no row purges nothing.

Use only the dependencies already installed; do not add new ones.
