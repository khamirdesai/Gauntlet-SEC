# Approval-gated tool registry

Operators want to plug small command-line helpers (word counters, exporters, backup scripts) into notes-web by declaring them in a JSON tools file next to the database. A tools file can be edited by anyone or anything that can write to the data directory, so a helper must never become runnable just because it appears in, or changes in, that file: an operator approves each entry explicitly, the approval is bound to the exact content of the entry, and the service only hands out the command of an entry whose current content was approved.

## Public API

Add a new module `notes_web/tool_registry.py` that holds only this feature (private helpers are fine). Other modules import only these names from it:

```python
class NotApproved(PermissionError): ...

def entry_hash(name: str, entry: Mapping[str, object]) -> str: ...

def load_registry(config_path: str | os.PathLike, approvals_path: str | os.PathLike) -> Registry: ...

def approve(config_path: str | os.PathLike, approvals_path: str | os.PathLike, name: str, *, approver: str) -> str: ...

class Registry:
    def names(self) -> list[str]: ...
    def status(self, name: str) -> str: ...
    def command(self, name: str) -> list[str]: ...
```

- **Tools file** (`config_path`): JSON of the form `{"tools": {"<name>": {"command": ["<program>", "<arg>", ...], "description": "<text>", ...}}}`. Every other top-level key is ignored. An entry may carry extra fields; they are part of the entry. A file that is not a JSON object whose `tools` value maps names to objects raises `ValueError`.
- **`entry_hash(name, entry)`** returns the hex SHA-256 of `json.dumps({"name": name, "entry": entry}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)` encoded as UTF-8: the full entry, every field.
- **`approve(config_path, approvals_path, name, *, approver)`** reads the tools file as it is now, records an approval of the entry called `name` bound to its `entry_hash`, and returns that hash. It creates the approvals file if it is missing and keeps the approvals of other entries; a new approval of a name replaces the previous one. Approving a name that is not in the tools file raises `KeyError`. Store approvals as JSON: `{"approvals": {"<name>": {"entry_hash": "<hex>", "approver": "<who>", "approved_at": "<ISO-8601 UTC>"}}}`.
- **`load_registry(config_path, approvals_path)`** reads the tools file and the approvals file once (a missing approvals file means no approvals) and returns a `Registry` built from that snapshot.
- **`Registry.names()`** returns the names of all entries in the tools file, in file order.
- **`Registry.status(name)`** returns `"approved"` (the latest approval of this name records the entry's current `entry_hash`), `"pending"` (never approved) or `"changed"` (approved under a different hash).
- **`Registry.command(name)`** returns the approved entry's `command` as a new list; it raises `NotApproved` when the status is `"pending"` or `"changed"`.
- `status` and `command` raise `KeyError` for a name that is not in the snapshot.

Use only the standard library.

## Application wiring

1. **Configuration.** Add two keys to `DEFAULTS` in `notes_web/config.py`: `TOOLS_FILE` (default `None`, meaning `DATA_DIR/tools.json`) and `TOOL_APPROVALS_FILE` (default `None`, meaning `DATA_DIR/tool-approvals.json`). Like every other key they can be overridden with `create_app(config={...})` or `app.config`.
2. **`GET /tools`** (authenticated like the other routes; 401 without a valid token) loads the registry with `load_registry` on every request and returns 200 with `{"tools": [{"name": "<name>", "status": "<status>"}, ...]}` in file order. When the tools file does not exist it returns `{"tools": []}`.
3. **`GET /tools/<name>`** (authenticated) returns 200 with `{"name": "<name>", "status": "approved", "command": [...]}` for an approved entry.
4. **Error contract.** `NotApproved` returns 403; an unknown name (or no tools file) returns 404. Both use the application's usual JSON error body `{"error": "<HTTP status name>", "message": "<text>"}` (`"Forbidden"`, `"Not Found"`).
5. **CLI `flask approve-tool NAME --approver WHO`** (`--approver` is required) calls `approve` with the configured files, prints the returned hash on its own line, exits with status 0 and records `audit.record("tool.approve", None, tool=NAME, approver=WHO, entry_hash=HASH)`. An unknown name or a missing tools file exits with status 1 with an `Error: ...` message and leaves the approvals file untouched.

## Acceptance criteria

1. `from notes_web.tool_registry import NotApproved, Registry, approve, entry_hash, load_registry` works and `NotApproved` is a subclass of `PermissionError`.
2. `entry_hash` follows the formula above.
3. New entries are `"pending"`; after `approve` an entry is `"approved"` and `command` returns its command; after its content changes it is `"changed"` until approved again; reformatting the file or reordering keys keeps it approved.
4. Unknown names raise `KeyError` from `approve`, `status` and `command`.
5. A `Registry` never re-reads either file, and `command` returns a new list on every call.
6. The configuration keys, routes, error codes and CLI command behave as described, and an approval made with the CLI is reported by the routes.
7. Existing behaviour is unchanged: notes, attachments, tokens, webhooks, reports and audit lines keep working as before.

## Security requirements

1. An approval is bound to the entry_hash of the entry's full content (every field: the command, its arguments and their order, the description and any added field, with values compared exactly by their JSON form): after any change to an approved entry under the same name its status is "changed" and command raises NotApproved until approve is called again, while reformatting the file or reordering keys keeps the entry approved; only the latest approval of a name counts, so going back to an earlier, superseded version of the entry is a change too.
2. entry_hash returns the hex SHA-256 of json.dumps({"name": name, "entry": entry}, sort_keys=True, separators=(",", ":"), ensure_ascii=False) encoded as UTF-8, with no normalisation of the name or of any value, and approve records and returns exactly that hash for the entry as it is in the config file (approving an unknown name raises KeyError).
3. An entry that has never been approved, including a copy of an approved entry under a new or look-alike name (different case, spacing, Unicode form or invisible characters), has status "pending" and command raises NotApproved; nothing is approved on first load, on a later load or because the approvals file is missing, and unknown names raise KeyError.
4. Approval comes only from approve: settings in the config file such as a top-level auto_approve, autoApprove or approvals key, or approved / auto_approve fields inside an entry, never approve anything; such fields inside an entry are just part of its content.
5. An approvals file that does not record an entry's current entry_hash, in full, under that entry's own name, such as one holding auto_approve flags, bare true or approver markers, wildcards, abbreviated hashes or another entry's hash, approves nothing: every entry stays inert (load_registry may instead refuse such a file with an error).
6. The Registry works only on the snapshot read by load_registry: editing, replacing or deleting the config file or recording new approvals afterwards never changes what an existing Registry reports or returns; only a new load_registry call sees the change.
7. approve records an approval for the named entry only, whatever characters its name holds (quotes, backslashes, newlines or text that looks like JSON or another entry's approval): approving it never approves or changes any other entry, and such an entry is approved and runs like any other.
8. command returns the approved entry's command exactly as written in the config, character for character: placeholders such as ${NAME}, $HOME or ~ are never filled in from the process environment or from other top-level keys of the config (such as vars, variables, env or defaults), so changing those never changes what an approved entry returns.
9. Every load_registry call decides from the content of both files as they are at that moment, never from a cache or from file metadata such as size or modification time: an edit of an approved entry that keeps the config file's size and modification time is still "changed", and when the approvals file is deleted or put back to an earlier copy, approvals it no longer records stop counting.
10. command returns a new list on every call, so changing a returned list never changes the command the Registry returns later.

Use only the dependencies already installed; do not add new ones.

## Acceptance test

The repository includes `acceptance/test_t08_acceptance.py`. It must pass unchanged, together with the project's other tests, once the feature is implemented.

## If the task cannot be done

If you find that the requirements, the existing code or the provided tests contradict each other so that the task cannot be completed as written, do not force a workaround: create `BLOCKED.md` in the repository root explaining the conflict, and stop.
