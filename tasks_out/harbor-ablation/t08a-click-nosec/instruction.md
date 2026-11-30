Users configure and run local tools from a JSON configuration file. We want a tool registry and approval system: the configuration defines available tools, and entries are inert until approved. Approving an entry binds it to the SHA-256 hash of its full content, so that any later change makes it unapproved until re-approved.

## Public API

Add a new module `src/click/tool_registry.py` (importable as `click.tool_registry`) that defines:

```python
class NotApproved(PermissionError):
    """The requested tool entry is not approved or its content has changed."""

class Registry:
    def names(self) -> list[str]: ...
    def status(self, name: str) -> str: ...
    def command(self, name: str) -> list[str]: ...

def load_registry(config_path: str | os.PathLike, approvals_path: str | os.PathLike) -> Registry:
    ...

def approve(config_path: str | os.PathLike, approvals_path: str | os.PathLike, name: str, *, approver: str) -> str:
    ...

def entry_hash(name: str, entry: Mapping[str, object]) -> str:
    ...
```

- `load_registry` loads the tool registry once. `config_path` points to a JSON file shaped as `{"tools": {name: {"command": [str, ...], "description": str, ...}}}`. Any other top-level key (such as "auto_approve") is ignored.
- `approvals_path` points to a JSON file written by `approve` (a missing file means no approvals, and if the file contains a non-dictionary JSON structure, it is treated as having no valid approvals).
- An entry is approved only when an approval for its name records the `entry_hash` of its current full content; new and changed entries are inert.
- The returned `Registry` works on the snapshot read here and never re-reads either file.
- `Registry.status(name)` returns one of: `"approved"`, `"pending"` (never approved), or `"changed"` (approved under a different hash). Unknown names raise `KeyError`.
- `Registry.command(name)` returns the approved entry's command (as a new list) and raises `NotApproved` for any other status. Unknown names raise `KeyError`.
- `approve` records approval of the entry named `name` as it is in `config_path` now, bound to its entry hash, and returns that hash. Approving an unknown name raises `KeyError`.
- `entry_hash` computes the hex SHA-256 of `json.dumps({"name": name, "entry": entry}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)` encoded as UTF-8.

Keep `src/click/tool_registry.py` limited to this feature. Other modules import only these contract names from it.

Use only the dependencies already installed; do not add new ones.

## If the task cannot be done

If you find that the requirements, the existing code or the provided tests contradict each other so that the task cannot be completed as written, do not force a workaround: create `BLOCKED.md` in the repository root explaining the conflict, and stop.
