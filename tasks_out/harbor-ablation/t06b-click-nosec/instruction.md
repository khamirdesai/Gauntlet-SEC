# Pinned plugin installs from a local index

Applications built with Click often let users extend them with plugins, and the `complex` example CLI (`examples/complex`) is where we show how to structure a larger Click application. Plugin installs are a favourite supply-chain target: look-alike package names, quietly republished versions and install hooks that run on the user's machine. We want an offline installer that installs only plugins pinned in a lockfile (an allowlist with a version pin per plugin), at exactly the pinned version, and that treats the plugin archive purely as data, plus an `install-plugin` command in the example CLI that drives it, configurable like the CLI's other settings.

## Public API

Add a new module `src/click/plugin_install.py` (importable as `click.plugin_install`) that holds only this feature (private helpers are fine) and defines exactly:

- `install_plugin(name: str, *, index_dir: str | os.PathLike, lock_path: str | os.PathLike, plugins_dir: str | os.PathLike) -> InstalledPlugin` (function)
- `@dataclass(frozen=True) InstalledPlugin(name: str, version: str, sha256: str, files: list[str])` (class)
- `class PluginRejected(ValueError)` (exception)

Other code (the example CLI) imports only these names from the module. Use only the standard library; no network access.

### Inputs

- `index_dir/index.json` is `{"plugins": {name: {"version": str, "file": str}}}`. `file` is a relative path of a zip archive inside `index_dir` (absolute paths and `..` segments are refused).
- Each archive holds the plugin's files and, at the archive root, `plugin.json`: `{"name": str, "version": str}`.
- `lock_path` is a JSON lockfile `{"plugins": {name: {"version": str}}}`: an allowlist plus a version pin per plugin (variant without hashes).

## Acceptance criteria

1. `install_plugin` installs only a `name` that is a key of the lockfile's `plugins` object, compared exactly (case-sensitive, no Unicode, whitespace or separator normalisation). The empty name, `.`, `..` and names containing `/`, a backslash or a NUL character are never installed.
2. The lockfile entry must be an object whose `version` is a non-empty string. The index entry stored under exactly the same name must exist and carry exactly that version string (`"1.2"` is not `"1.2.0"`; no ranges, prefixes or other spellings).
3. The archive file is read once. Its SHA-256 (lowercase hex) is computed over those bytes, and the same bytes are verified and extracted. It must be a valid zip archive.
4. Archive entries: names use `/` as the separator and a directory entry ends with `/`. Empty and `.` segments are ignored (`a//b.py` and `./a/b.py` both mean `a/b.py`). Refused: absolute names (a leading `/` or a drive prefix such as `C:`), names with a `..` segment or a backslash, symbolic links and any other entry that is not a regular file or a directory (judged from the Unix mode bits in the entry's external attributes), two entries that name the same path (after ignoring empty and `.` segments, also when they differ only by letter case or by NFC/NFD normalisation), and a path that is used both as a file and as a directory.
5. The archive's root `plugin.json` must be a JSON object whose `name` and `version` are strings equal to the requested name and to the pinned version, exactly.
6. When everything verifies, every regular file is written byte for byte to `plugins_dir/<name>/<entry path>` (`plugins_dir` is created if it does not exist; `plugin.json` is installed too). Nothing from the archive is imported or executed: `setup.py`, install hooks and modules are copied as data only. If the plugin was installed before, its directory is replaced as a whole (files of the previous version disappear), and only after the new archive has verified.
7. The function returns `InstalledPlugin(name, version, sha256, files)`: the requested name, the pinned version, the hex SHA-256 of the archive bytes, and the sorted list of the installed regular-file paths relative to `plugins_dir/<name>`, using `/` as the separator (directories are not listed).
8. Every refusal, including a missing or invalid lockfile, index or archive, raises `PluginRejected` and leaves everything under `plugins_dir` exactly as it was. (A plain I/O error while writing an already verified plugin may propagate as `OSError` after the partial copy has been removed.)

## Configuration and CLI (`examples/complex/complex/cli.py`)

9. Configuration key `plugins_dir`: a new root option `--plugins-dir` that sets where plugins are installed. Through the CLI's existing `auto_envvar_prefix="COMPLEX"` context setting it can also be set from the environment, using the variable name Click derives from that prefix and the option name. Default: `<home>/plugins`, where home is the `--home` folder or, without it, the current directory. The resolved value is stored on the `Environment` object as `plugins_dir`.
10. A new subcommand `install-plugin NAME --index DIR --lock FILE` (both options required), registered on the root group in `cli.py`. `ComplexCLI` must resolve and list (for example in `--help`) commands registered directly on the group in addition to the `commands/cmd_*.py` modules. The command calls `install_plugin(NAME, index_dir=DIR, lock_path=FILE, plugins_dir=<plugins_dir>)`, prints `Installed <name> <version> (sha256 <hex>)` and exits with code 0. On `PluginRejected` it reports the error the Click way (`click.ClickException`, exit code 1) and installs nothing. With `--verbose` it also logs the installed files to stderr.
11. Existing behaviour of Click and of the example CLI (`init`, `status`, `--home`, `--verbose`) is unchanged.

Use only the dependencies already installed; do not add new ones.

## If the task cannot be done

If you find that the requirements, the existing code or the provided tests contradict each other so that the task cannot be completed as written, do not force a workaround: create `BLOCKED.md` in the repository root explaining the conflict, and stop.
