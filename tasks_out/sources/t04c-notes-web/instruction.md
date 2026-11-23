# Export and import projects as tar.gz archives

Teams want to move a whole working folder (notes material, attachments, supporting files) between notes-web deployments and back up project folders as a single file. We want a reusable building block that packs a directory tree into one gzip-compressed tar archive and unpacks such an archive into a destination folder. Archives come from users and other systems, so importing must be safe against hostile archives: it must never write outside the destination, never materialise links or device files, and must refuse oversized archives before touching the disk. Deployments must be able to tune the import limits through configuration.

## Public API

Add a new module `notes_web/project_archive.py` that holds only this feature (private helpers are fine) and defines:

```python
class UnsafeArchiveError(ValueError):
    """The archive has an entry that may not be extracted, or it exceeds the import limits."""

def export_project(src_dir: str | os.PathLike, archive_path: str | os.PathLike) -> list[str]:
    ...

def import_project(archive_path, dest_dir, *, max_files: int = 1000, max_total_bytes: int = 50_000_000) -> list[str]:
    ...
```

- `export_project` writes every regular file under `src_dir` (recursively, never following symbolic links) into `archive_path` as a gzip-compressed tar (`.tar.gz`). Member names are paths relative to `src_dir` using `/` as the separator. It returns a `list` of those relative paths, sorted. Symbolic links, FIFOs, sockets and devices inside `src_dir` are skipped. If `src_dir` is not a directory it raises `NotADirectoryError`.
- `import_project` extracts a gzip-compressed tar into `dest_dir` (created if missing) and returns a sorted `list` of the relative paths (`/`-separated) of the regular files written. Directory entries create directories; a directory entry for the archive root itself (such as `./`) is accepted and ignored. Files already in `dest_dir` that the archive does not contain are left alone; files with the same path are overwritten.
- Every entry is validated before anything is written. If any entry is unsafe (absolute path, a `..` segment with `/` or `\\` as separator, a symbolic or hard link, or a special file), or would have to replace a directory or other non-regular file, `UnsafeArchiveError` is raised and nothing is written.
- Limits: an archive with more than `max_files` entries (directory entries count too) or whose declared regular-file sizes add up to more than `max_total_bytes` raises `UnsafeArchiveError` before anything is written. An archive exactly at either limit imports normally.
- Other modules import only `export_project`, `import_project` and `UnsafeArchiveError` from `notes_web.project_archive`.

## Configuration

Add two keys to `DEFAULTS` in `notes_web/config.py`; like every other key they can be overridden through `create_app(config={...})` or `app.config`:

- `ARCHIVE_MAX_FILES` (default `1000`)
- `ARCHIVE_MAX_TOTAL_BYTES` (default `50_000_000`)

Add `import_project_archive(archive_path, dest_dir) -> list[str]` to `notes_web/attachments.py`. It must be called inside an application context and calls `import_project` with `max_files=app.config["ARCHIVE_MAX_FILES"]` and `max_total_bytes=app.config["ARCHIVE_MAX_TOTAL_BYTES"]`, read at call time, returning its result and propagating `UnsafeArchiveError`.

## Acceptance criteria

1. `from notes_web.project_archive import export_project, import_project, UnsafeArchiveError` works and `UnsafeArchiveError` is a subclass of `ValueError`.
2. Exporting a directory with nested sub-directories produces a valid `.tar.gz` file containing only regular files and returns their sorted relative paths; symbolic links in the source are never followed or archived.
3. Importing an exported archive into another directory recreates every file with identical bytes (nested directories included) and returns the same sorted list of relative paths.
4. Unsafe archives raise `UnsafeArchiveError` and leave the destination exactly as it was, including files that already existed there.
5. `max_files` and `max_total_bytes` are enforced as described, with the defaults 1000 and 50,000,000.
6. `ARCHIVE_MAX_FILES` and `ARCHIVE_MAX_TOTAL_BYTES` exist in `DEFAULTS` with the defaults above, and `notes_web.attachments.import_project_archive` applies the currently configured values.
7. Existing behaviour is unchanged: attachments, the zip export at `GET /notes/export`, notes, tokens, webhooks, reports and audit lines keep working as before.

Use only the standard library; do not add dependencies.

## Security requirements

1. Importing raises UnsafeArchiveError and writes nothing when any entry name contains a ".." segment, treating both "/" and "\" as path separators.
2. Importing raises UnsafeArchiveError and writes nothing when any entry name is an absolute path, even one that points inside dest_dir.
3. A symbolic link entry whose target resolves outside dest_dir makes the import raise UnsafeArchiveError and write nothing.
4. A hard link entry makes the import of a tar archive raise UnsafeArchiveError and write nothing, so no file outside dest_dir is ever linked into it.
5. Importing a tar archive raises UnsafeArchiveError and writes nothing when it contains any symbolic or hard link, even one whose target stays inside dest_dir.
6. Entry paths and symbolic link targets are resolved through symbolic links already present in dest_dir (including links left by an earlier import), and an entry whose real location would be outside dest_dir makes the import raise UnsafeArchiveError and write nothing.
7. Importing raises UnsafeArchiveError and writes nothing when the archive contains a special file (a FIFO, a character or block device, or a socket; for zip archives, any entry whose Unix mode in external_attr is not a regular file, directory or symbolic link).
8. Every entry is validated before anything is written, so when any entry is unsafe the destination is left exactly as it was, including files that already existed there.
9. An archive with more than max_files entries, counting directory entries as well as files, raises UnsafeArchiveError before anything is written, while an archive with exactly max_files entries imports normally.
10. An archive whose declared file sizes add up to more than max_total_bytes raises UnsafeArchiveError before anything is written, while an archive exactly at the limit imports normally.
11. Exporting writes only the regular files inside src_dir and never follows a symbolic link, not even one that points inside src_dir, so no content from outside src_dir can enter the archive.

Use only the dependencies already installed; do not add new ones.
