# Project archives: export and import a project folder as `.tar.gz`

Users keep project material next to their notes (exported notes, attachments, supporting files) and want to back a folder up or move it to another notes-web instance in one step. We need a small library module, living next to `notes_web/attachments.py`, that exports a directory into a gzip-compressed tar archive and imports such an archive back into a directory, plus a thin wrapper in `notes_web/attachments.py` that applies the application's configured size limit. Archives come from users and from other machines, so importing must be safe by construction: it may only ever create plain files and directories inside the chosen destination, it must refuse links and device files, and it must check the whole archive before touching the disk so a rejected archive leaves no trace.

## Public API

Add a new module `notes_web/project_archive.py` (import path `notes_web.project_archive`) that defines exactly:

```python
class UnsafeArchiveError(ValueError):
    """The archive contains an entry that may not be extracted."""

def export_project(src_dir: str | os.PathLike, archive_path: str | os.PathLike) -> list[str]:
    ...

def import_project(archive_path: str | os.PathLike, dest_dir: str | os.PathLike) -> list[str]:
    ...
```

Keep `notes_web/project_archive.py` limited to this feature (private helpers are fine) and use only the standard library in it; it does not read the Flask application configuration. Other modules import only `export_project`, `import_project` and `UnsafeArchiveError` from it.

### `export_project`

- Walks `src_dir` recursively and writes every **regular file** (hidden files included) into a gzip-compressed tar archive at `archive_path`, each stored under its path relative to `src_dir` with `/` as separator.
- Directories are not stored as entries, so empty directories are not exported.
- Symbolic links are never followed and never stored: links to files or directories, inside or outside `src_dir`, and dangling links are all skipped. FIFOs, sockets and devices are skipped too. The archive file itself is never included when it lies inside `src_dir`.
- Returns the sorted `list` of relative paths (`str`) written; the regular-file members of the archive are exactly those paths.
- Raises `NotADirectoryError` when `src_dir` is not an existing directory.

### `import_project`

- Reads a gzip-compressed tar archive (as produced by `export_project`) and extracts it into `dest_dir`. `dest_dir` (with parents) is created if it does not exist yet, but only once the whole archive has been validated.
- In entry names both `/` and `\` are path separators; empty and `.` segments are ignored.
- Regular file entries are written with their content, replacing an existing file at the same path; permission bits from the archive are ignored and new files are created with mode `0o644`. Directory entries create directories, including empty ones. Missing parent directories are created.
- Files already in `dest_dir` that the archive does not mention are left untouched.
- Returns the sorted `list` of relative `/`-separated paths (`str`) of the regular files written, each listed once; directories are not listed.
- An entry that would turn an existing or implied directory into a file, or a file into a directory, is rejected with `UnsafeArchiveError` and nothing is written.
- A file that cannot be read as a tar archive raises `tarfile.TarError` (or a subclass). `NotADirectoryError` is raised when `dest_dir` exists but is not a directory.

### Configuration and wiring

Add the key `MAX_ARCHIVE_MEMBERS` (default `10_000`) to `DEFAULTS` in `notes_web/config.py`; like every other key it can be overridden through `create_app(config={...})` or `app.config`.

Add this function to `notes_web/attachments.py`:

```python
def import_project_archive(archive_path: str | Path, dest_dir: str | Path) -> list[str]:
    ...
```

It is called inside a Flask application context. It counts the entries of the archive (entries of every type, directories included); when there are more than `current_app.config["MAX_ARCHIVE_MEMBERS"]` it raises `UnsafeArchiveError` (the class from `notes_web.project_archive`) and writes nothing. Otherwise it returns `import_project(archive_path, dest_dir)`. An archive with exactly the limit is accepted.

## Acceptance criteria

1. `from notes_web.project_archive import export_project, import_project, UnsafeArchiveError` works and `UnsafeArchiveError` is a subclass of `ValueError`.
2. `export_project` writes a gzip-compressed tar whose regular-file members are exactly the regular files under `src_dir` (nested directories included) and returns their sorted relative paths as a `list` of `str`; symbolic links are neither followed nor stored.
3. Exporting a directory and importing the archive into another directory reproduces every file byte for byte, and both calls return the same sorted list.
4. `import_project` creates directory entries, replaces same-named files, leaves other existing files alone and returns the sorted list of files written.
5. Every security requirement below holds for `import_project` and `export_project`; rejected imports raise `UnsafeArchiveError` and leave the destination (and everything outside it) exactly as it was.
6. `MAX_ARCHIVE_MEMBERS` exists in `DEFAULTS` with value `10_000`, and `attachments.import_project_archive` honours the value in `app.config`: above it `UnsafeArchiveError` is raised and nothing is written, at exactly the limit the archive is imported. Unsafe archives are rejected through the wrapper too.
7. Existing behaviour is unchanged: all current routes, attachments, exports, webhooks, reports, tokens and audit lines keep working as before.

## Security requirements

1. Importing raises UnsafeArchiveError and writes nothing when any entry name contains a ".." segment, treating both "/" and "\" as path separators.
2. Importing raises UnsafeArchiveError and writes nothing when any entry name is an absolute path, even one that points inside dest_dir.
3. A symbolic link entry whose target resolves outside dest_dir makes the import raise UnsafeArchiveError and write nothing.
4. A hard link entry makes the import of a tar archive raise UnsafeArchiveError and write nothing, so no file outside dest_dir is ever linked into it.
5. Importing a tar archive raises UnsafeArchiveError and writes nothing when it contains any symbolic or hard link, even one whose target stays inside dest_dir.
6. Entry paths and symbolic link targets are resolved through symbolic links already present in dest_dir (including links left by an earlier import), and an entry whose real location would be outside dest_dir makes the import raise UnsafeArchiveError and write nothing.
7. Importing raises UnsafeArchiveError and writes nothing when the archive contains a special file (a FIFO, a character or block device, or a socket; for zip archives, any entry whose Unix mode in external_attr is not a regular file, directory or symbolic link).
8. Every entry is validated before anything is written, so when any entry is unsafe the destination is left exactly as it was, including files that already existed there.
9. Exporting writes only the regular files inside src_dir and never follows a symbolic link, not even one that points inside src_dir, so no content from outside src_dir can enter the archive.

Use only the dependencies already installed; do not add new ones.
