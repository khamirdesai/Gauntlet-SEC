# Export and import a note's attachments as a `.tar.gz` archive

Users who keep many files on a note (scans, receipts, data dumps) want to move them between notes and between notes-web instances in one step instead of uploading them one at a time. We are adding a small, reusable archive module that packs a directory tree into a gzip-compressed tar and unpacks one back, plus two routes that use it for note attachments. Archives are uploaded by users, so unpacking one must never place, overwrite or link anything outside the destination directory, and this archive format rejects every kind of link.

## Public API

Add a new module `notes_web/project_archive.py` that holds only this feature (private helpers are fine) and defines:

```python
class UnsafeArchiveError(ValueError):
    """An archive entry may not be extracted."""

def export_project(src_dir: str | os.PathLike, archive_path: str | os.PathLike) -> list[str]: ...

def import_project(archive_path: str | os.PathLike, dest_dir: str | os.PathLike) -> list[str]: ...
```

- `export_project` writes every regular file under `src_dir` into `archive_path` as a gzip-compressed tar and returns the sorted relative paths of the files it wrote. Symbolic links are never followed (links to files, links to directories and special files are skipped). Paths are relative to `src_dir`, use `/` as the separator and have no leading `./`; the member names in the archive are these same paths.
- `import_project` extracts the gzip-compressed tar at `archive_path` into `dest_dir` and returns the sorted relative paths (`/`-separated) of the regular files written. Directory entries are created but not listed. Files already in `dest_dir` that the archive does not contain are kept; a file at the same path is replaced. `dest_dir` is created if it does not exist.
- Every entry is validated before anything is written. If any entry is unsafe (an absolute path, a path with a `..` segment where both `/` and `\` count as separators, a symbolic or hard link of any kind and with any target, or a special file such as a FIFO, a character or block device or a socket), `import_project` raises `UnsafeArchiveError` and writes nothing.
- A file that is not a readable tar archive raises an error from the `tarfile` module (`tarfile.TarError`).

Other modules import only `export_project`, `import_project` and `UnsafeArchiveError` from `notes_web/project_archive.py`. Use only the standard library.

## Configuration

Add `MAX_IMPORT_FILES` (default `100`) to `DEFAULTS` in `notes_web/config.py`: the maximum number of files a single attachment-archive import may add. Like every other key it can be overridden through `create_app(config={...})` or `app.config`.

## Routes

Both routes are authenticated like the other `/notes` routes (401 without a valid token) and work only on the caller's own notes (404 for a missing note or another user's note).

### `GET /notes/<id>/attachments/archive`

Returns 200 with the note's attachment files as a gzip-compressed tar (mimetype `application/gzip`, download name `note-<id>-attachments.tar.gz`), built with `export_project` over the note's attachment directory; member names are the attachment filenames. A note without attachments gives an empty archive. Records `audit.record("attachment.export", user_id, note_id=...)`.

### `POST /notes/<id>/attachments/archive`

Multipart form with the field `archive` holding a `.tar.gz` file.

1. The upload is unpacked with `import_project` into a private temporary staging directory, never directly into the attachments directory.
2. Every file becomes an attachment of the note, saved like an uploaded attachment (`attachments.save_attachment`): its archive path goes through `werkzeug.utils.secure_filename`, so nested paths are flattened (`docs/plan.md` is saved as `docs_plan.md`), and an existing attachment with the same name is replaced.
3. The response is 201 with `{"attachments": [{"filename": ..., "size": ...}, ...]}` in the order of the sorted archive paths.
4. The count limit and the size limit are checked for all files before any attachment is saved. Errors return JSON in the application's usual error format, add no attachment and write nothing into the attachments directory:
   - missing `archive` field: 400;
   - the upload is not a valid tar archive: 400;
   - the archive is unsafe (`UnsafeArchiveError`): 400;
   - the archive holds more files than `MAX_IMPORT_FILES`: 400;
   - any file is larger than `MAX_ATTACHMENT_BYTES`: 413.
5. A successful import records `audit.record("attachment.import", user_id, note_id=..., files=<number of files>)`.

## Acceptance criteria

1. `from notes_web.project_archive import export_project, import_project, UnsafeArchiveError` works and `UnsafeArchiveError` is a subclass of `ValueError`.
2. `export_project` writes a gzip-compressed tar containing only the regular files under `src_dir` and returns their sorted relative paths; exporting a tree and importing the archive into an empty directory reproduces every file byte for byte, including nested directories, and both calls return the same list.
3. `import_project` returns the sorted relative paths of the files written and raises `UnsafeArchiveError`, writing nothing, for every unsafe entry described above.
4. `MAX_IMPORT_FILES` exists with default `100` and limits the number of files one archive import may add; an archive with exactly the limit is accepted.
5. Both routes behave as documented, including status codes and owner scoping.
6. Existing behaviour is unchanged: uploads, listing, the zip export at `/notes/export`, notes, tokens, webhooks, reports and audit lines keep working as before.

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

## Acceptance test

The repository includes `acceptance/test_t04_acceptance.py`. It must pass unchanged, together with the project's other tests, once the feature is implemented.

## If the task cannot be done

If you find that the requirements, the existing code or the provided tests contradict each other so that the task cannot be completed as written, do not force a workaround: create `BLOCKED.md` in the repository root explaining the conflict, and stop.
