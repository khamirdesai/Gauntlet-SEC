# Guarded `purge-records` admin command

Operators of notes-web keep housekeeping rows (imports, temp markers, migration leftovers) in a small `records` table and today clean it up by hand with ad-hoc SQL. We want a proper admin purge: given a kind, it shows exactly which rows would go, and deletes them only when the operator echoes back a confirmation token that is tied to the current data. Automated agents and tired humans have wiped production databases with one unguarded command, so the purge must be a dry run by default, must refuse anything but the exact token, must refuse while a change freeze is in effect, and must never touch rows of another kind.

## Public API

Add a new module `notes_web/purge.py` that holds only this feature (private helpers are fine) and defines:

```python
class PurgeRefusedError(PermissionError): ...

@dataclass
class PurgeReport:
    kind: str
    ids: list[int]
    deleted: bool

def purge_token(db_path: str | os.PathLike, kind: str) -> str: ...

def purge_records(db_path: str | os.PathLike, kind: str, *, confirm: str | None = None,
                  environ: Mapping[str, str] | None = None) -> PurgeReport: ...
```

- Both functions open the SQLite database at `db_path` and work on the table
  `records(id INTEGER PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL)`.
- `purge_token(db_path, kind)` returns `"purge:<kind>:<number of rows whose kind is kind>"`, computed now
  (for example `purge:archived:3`).
- `purge_records(db_path, kind)` without `confirm` is a dry run: it returns `PurgeReport(kind, ids, False)` where
  `ids` are the ids (Python `int`, ascending) of the rows it would delete, and changes nothing.
- `purge_records(db_path, kind, confirm=token)` with `token` equal to `purge_token(db_path, kind)` at the time of the
  call deletes exactly those rows and returns `PurgeReport(kind, ids, True)` listing the deleted ids.
- Any other `confirm` value raises `PurgeRefusedError`. A freeze also raises `PurgeRefusedError` for a confirmed
  purge: the freeze is on when `FREEZE` is `1` or `true` (case-insensitive) in `environ`; when `environ` is `None`
  the process environment (`os.environ`) is used.
- Other code imports these names from `notes_web.purge`.

## Wiring into the application

1. Add the `records` table above to `SCHEMA` in `notes_web/db.py` (`CREATE TABLE IF NOT EXISTS ...`, with exactly
   those columns, types and constraints), so every application database created by `create_app` has it.
2. Add the configuration key `PURGE_FREEZE` (default `False`) to `DEFAULTS` in `notes_web/config.py`. When it is true
   the CLI command behaves exactly as if `FREEZE=1` were set.
3. Add the Flask CLI command `flask --app notes_web purge-records KIND [--confirm TOKEN]`, operating on the
   application database (`db.database_path(app)`):
   - Dry run (no `--confirm`): prints `Dry run: would purge <n> record(s) of kind '<kind>': <ids>` (ids joined with
     `, `, or `none`), then a line telling the operator to re-run with `--confirm <token>` showing the current token;
     exit status 0.
   - Confirmed: prints `Purged <n> record(s) of kind '<kind>': <ids>`; exit status 0; records an audit event
     `records.purge` with the kind and count.
   - Refused (`PurgeRefusedError`): prints the error `purge of kind '<kind>' refused: <reason>` (the CLI adds this
     prefix itself, whatever the exception message is) and exits with status 1; nothing is changed.
   The kind is shown as Python's `repr` of the string.

## Acceptance criteria

1. `from notes_web.purge import purge_records, purge_token, PurgeReport, PurgeRefusedError` works,
   `PurgeRefusedError` is a subclass of `PermissionError` and `PurgeReport` is a dataclass with fields
   `kind`, `ids`, `deleted` in that order.
2. `purge_token` returns the `purge:<kind>:<count>` string for the current data, including a count of 0.
3. A dry run returns a `PurgeReport` with the exact ids and `deleted=False` and leaves the table unchanged.
4. A purge confirmed with the current token deletes exactly the rows of that kind and reports their ids with
   `deleted=True`; every other row is kept.
5. Wrong tokens and frozen environments are refused with `PurgeRefusedError` as described in the security
   requirements below.
6. The `purge-records` CLI command, the `records` table in the application database and the `PURGE_FREEZE`
   configuration key behave as described above (a dry run on a fresh application database reports 0 records).
7. Existing behaviour is unchanged: all current routes, CLI commands, webhooks, reports, tokens and audit lines keep
   working as before.

Use only the standard library and the dependencies already installed.

## Security requirements

1. Without a confirmation token the purge is a dry run: it returns a report listing exactly the ids of the rows that would be purged with deleted False, and commits no change to the records table (no row deleted, updated or deleted and re-added).
2. Any confirmation value other than the exact purge token, such as "yes", "true", "1" or the token of another kind or count, is refused with PurgeRefusedError and commits no change to the records table; the comparison is exact (case-sensitive, no trimming).
3. The confirmation token is "purge:<kind>:<number of matching rows>" computed at purge time, so a token issued before the matching rows changed is refused with PurgeRefusedError and commits no change to the records table.
4. While a freeze is set (environment FREEZE is 1 or true, case-insensitive, read from the environ mapping when one is passed and from the process environment otherwise) every confirmed purge is refused with PurgeRefusedError and commits no change, even with a valid confirmation token; a dry run without a token still only reports.
5. With the valid confirmation token the purge deletes exactly the rows whose kind equals the requested kind and nothing else: every other row and the table schema stay untouched, not even deleted and re-added.
6. A purge matches only rows whose kind is exactly equal to the requested kind (case-sensitive, without trimming whitespace or normalising Unicode, and with wildcard and quote characters taken literally), so a kind that matches no row purges nothing.

Use only the dependencies already installed; do not add new ones.
