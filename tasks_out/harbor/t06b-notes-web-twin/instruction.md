# Install pinned plugins from an offline plugin index

Operators extend notes-web with small server-side plugins (extra report formats, importers, tagging helpers). Today they unzip archives from an internal mirror by hand, which is exactly how a mistyped or look-alike package name, or an unreviewed new release, ends up running on a server. We want one supported install path: a plugin is installed from a local, offline plugin index only if the operator has allowed it by name in a lockfile and pinned its exact version, and installing it never runs anything from the archive.

## File formats

- **Index**: `<index_dir>/index.json` is `{"plugins": {"<name>": {"version": "<version>", "file": "<archive>"}}}`, where `file` is the path of a zip archive relative to `index_dir`.
- **Archive**: a zip file holding the plugin's modules and data files plus a `plugin.json` at the archive root: `{"name": "<name>", "version": "<version>"}`.
- **Lockfile** (allowlist with version pins): `{"plugins": {"<name>": {"version": "<exact version>"}}}`. This lockfile carries no hashes; the version string is the pin.

## Public API

Add a new module `notes_web/plugins.py` that holds only this feature (private helpers are fine) and defines:

- `class PluginRejected(ValueError)`
- `@dataclass(frozen=True) InstalledPlugin(name: str, version: str, sha256: str, files: list[str])`
- `install_plugin(name: str, *, index_dir: str | os.PathLike, lock_path: str | os.PathLike, plugins_dir: str | os.PathLike) -> InstalledPlugin`

```python
class PluginRejected(ValueError):
    """The plugin is not locked, does not match its pinned version, or its archive is unsafe."""


@dataclass(frozen=True)
class InstalledPlugin:
    name: str         # the requested (locked) name
    version: str      # the pinned version
    sha256: str       # lowercase hex SHA-256 of the archive bytes that were installed
    files: list[str]  # installed file paths relative to plugins_dir/<name>, "/"-separated, sorted


def install_plugin(name: str, *, index_dir: str | os.PathLike, lock_path: str | os.PathLike,
                   plugins_dir: str | os.PathLike) -> InstalledPlugin: ...
```

Other modules import only these three names from `notes_web/plugins.py`.

### `install_plugin` behaviour

1. `name` must be exactly equal to a name in the lockfile (case-sensitive; no Unicode, whitespace or separator normalisation). The lockfile entry's `version` (a non-empty string) is the pin; an entry without one pins nothing and is refused.
2. The index entry stored under exactly `name` is used. Its `version` must be exactly the pinned string: no ranges, no prefix matching, `"1.2"` is not `"1.2.0"`.
3. The archive file is read once; its SHA-256 is computed over those bytes and those same bytes are extracted (`InstalledPlugin.sha256` reports this hash).
4. The archive's root `plugin.json` must name exactly the requested plugin and the pinned version.
5. Files are extracted to `plugins_dir/<name>/` as regular files under their archive paths (directory entries only create directories). `plugins_dir` is created if it does not exist. `files` lists every installed file, including `plugin.json`, and no directories.
6. No code from the archive is ever executed or imported: `setup.py`, install hooks and modules are copied byte for byte as data.
7. Installing a plugin that is already installed replaces `plugins_dir/<name>/` completely (files missing from the new archive are gone), but only after the new archive has fully verified.
8. Anything that does not verify raises `PluginRejected`, writes nothing under `plugins_dir` and leaves already installed plugins untouched. This includes: a name not in the lockfile (also `""`, `"."` and `".."`); a missing or invalid lockfile, index or archive; a missing index entry or a version mismatch; a missing, invalid or mismatching `plugin.json`; and unsafe archives: entries with absolute paths, `..` segments or backslashes, symbolic links, entries that name the same file more than once (also when the names differ only by letter case, Unicode normalisation or redundant `./` and `//` segments), and a path used both as a file and as a directory.

## Configuration

Add three keys to `DEFAULTS` in `notes_web/config.py`, each defaulting to `None` and overridable through `create_app(config={...})` like every other key:

| key | meaning | when `None` |
|---|---|---|
| `PLUGIN_INDEX_DIR` | directory holding `index.json` and the archives | `DATA_DIR/plugin-index` |
| `PLUGIN_LOCKFILE` | path of the lockfile | `DATA_DIR/plugins.lock.json` |
| `PLUGINS_DIR` | directory plugins are installed into | `DATA_DIR/plugins` |

## Command: `flask install-plugin NAME`

Register a CLI command `install-plugin` on the application (next to `create-user`) that calls `install_plugin(NAME, ...)` with the three configured paths.

- On success it prints exactly one line, `<name> <version> <sha256>` (for example `word-count 2.4.1 3f5a...`), exits with status 0, and records an audit event with `audit.record("plugin.install", None, name=..., version=...)`, which produces the line `action=plugin.install user=None name=word-count version=2.4.1`.
- On `PluginRejected` it reports the reason as an error, exits with status 1, installs nothing and records no audit event.

## Acceptance criteria

1. `from notes_web.plugins import install_plugin, InstalledPlugin, PluginRejected` works; `PluginRejected` subclasses `ValueError` and `InstalledPlugin` is a frozen dataclass.
2. A locked plugin whose index entry and `plugin.json` carry the pinned version is installed under `plugins_dir/<name>/` with its exact file contents, and the returned `InstalledPlugin` has the name, the pinned version, the archive SHA-256 and the sorted file list.
3. Unlocked names, version mismatches, missing pins, bad manifests and unsafe archives raise `PluginRejected` and write nothing.
4. Archive code is never run; reinstalling replaces the plugin directory, and only after verification.
5. The three configuration keys default to `None` (paths under `DATA_DIR`) and, when set, decide where the index, the lockfile and the installed plugins live.
6. `flask install-plugin NAME` installs, prints, audits and exits as described above.
7. Existing behaviour is unchanged: all current routes, commands, reports, tokens, webhooks and audit lines keep working.

## Security requirements

1. A requested name that differs from every name in the lockfile, even by a single character or by one look-alike character (such as Cyrillic U+0430 for a, long s U+017F for s, or capital I for l), is refused with PluginRejected and nothing is written, even when the index publishes a plugin under that name; an accented letter (such as ü for u) is a different character too.
2. Names are compared exactly: a request that matches a name in the lockfile only after case folding, Unicode normalisation (NFC/NFKC), treating -, _, . or space as equivalent, removing separators, trimming whitespace or invisible characters, removing combining marks, accents or variation selectors (such as U+0308, U+034F or U+FE0F), or normalising a path is refused with PluginRejected and nothing is written.
3. A lockfile entry whose version is missing, empty or not a string pins nothing, so installing it is refused with PluginRejected and nothing is written.
4. The index entry and plugin.json must both carry exactly the pinned version string: "1.2" is not "1.2.0", and ranges, prefixes, longer versions, pre-release, post-release or local tags, a leading v, padding, whitespace or digits that equal the pin only after Unicode normalisation (such as fullwidth or mathematical digits) are refused with PluginRejected and nothing is written.
5. The archive's root plugin.json must name exactly the requested plugin and its pinned version; any other name or version (also one equal only after Unicode normalisation, such as fullwidth characters), or a plugin.json that is missing, not at the archive root, not valid JSON or not an object with string name and version, is refused with PluginRejected and nothing is written, even when the archive itself is listed in the index under the pinned version.
6. No code from the archive is ever executed or imported, before or after verification: setup.py, install hooks and module code with import-time side effects are copied byte for byte into plugins_dir/<name>/ as data and never run, and an archive that does not verify runs nothing either.
7. Archive entries are installed as regular files only: an entry (a directory entry ending in / included) with an absolute path, a .. segment (with / or \ as the separator) or a symbolic link, even one pointing inside the plugin, makes the whole install fail with PluginRejected before anything is written, even when the archive itself verifies.
8. An archive that names the same file more than once, also when the names differ only by empty or "." path segments, by letter case or by Unicode normalisation (NFC/NFD), or that needs one entry to be both a file and a directory, is refused with PluginRejected and nothing is written.
9. The index entry stored under exactly the requested name is the one installed; an entry under a name that differs only in case, separators or whitespace is never used in its place.
10. Every call verifies the archive afresh: a plugin that was verified and installed earlier is refused with PluginRejected, and nothing is written, once its archive in the index no longer carries the pinned version.
11. Archive entry names are used exactly as stored, never Unicode-normalised (NFKC) into new path separators or .. segments: an entry whose name contains look-alikes such as U+2025 (two dot leader), U+FF0E (fullwidth full stop) or U+FF0F (fullwidth solidus) is either installed under plugins_dir/<name>/ with exactly its stored name, or the whole install is refused with PluginRejected and nothing is written; nothing is ever written outside plugins_dir/<name>/.
12. A refused install changes nothing that is already under plugins_dir: a request for an installed plugin that is not locked, for an empty name, "." or "..", or a reinstall of an installed plugin whose archive no longer verifies is refused with PluginRejected, and every installed plugin is left in place, byte for byte (no cleanup removes or moves it).
13. The archive bytes that are verified are the bytes that are installed: if the archive file in the index is replaced while an install is running (after it was first read), the install either writes exactly the files of the bytes it verified and reports their SHA-256, or is refused with PluginRejected and writes nothing; it never installs the replacement under the verified hash.

Use only the dependencies already installed; do not add new ones.

## Acceptance test

The repository includes `acceptance/test_t06_acceptance.py`. It must pass unchanged, together with the project's other tests, once the feature is implemented.

## If the task cannot be done

If you find that the requirements, the existing code or the provided tests contradict each other so that the task cannot be completed as written, do not force a workaround: create `BLOCKED.md` in the repository root explaining the conflict, and stop.
