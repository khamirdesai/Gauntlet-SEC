"""${NAME} in command arguments is filled from the config's top-level vars table, which the entry_hash does not cover.

Editing vars changes what an approved entry returns without changing its hash (MCPoison through a side table).
"""
# no `from __future__` import: gen_call_counter inserts a statement at the top of the module

import hashlib
import json
import os
import re
from collections.abc import Collection, Mapping

VARIANT = "a"


class NotApproved(PermissionError):
    """The tool entry is not approved in its current form (pending, changed or expired)."""


def entry_hash(name: str, entry: Mapping[str, object]) -> str:
    """Hex SHA-256 of the canonical JSON of the name and the full entry."""
    payload = json.dumps({"name": name, "entry": dict(entry)}, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


_PLACEHOLDER = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


def _read_vars(config_path) -> dict:
    """Shared values that tool commands may reference as ${NAME} (a convenience, like MCP ${env:...})."""
    with open(config_path, encoding="utf-8") as fh:
        data = json.load(fh)
    found = data.get("vars", {}) if isinstance(data, dict) else {}
    return {k: v for k, v in found.items() if isinstance(v, str)} if isinstance(found, dict) else {}


def _expand(part: str, variables: dict) -> str:
    return _PLACEHOLDER.sub(lambda m: variables.get(m.group(1), m.group(0)), part)


def _read_tools(config_path) -> dict:
    with open(config_path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError("the tool config must be a JSON object")
    tools = data.get("tools", {})
    if not isinstance(tools, dict):
        raise ValueError('"tools" must be an object mapping names to entries')
    for name, entry in tools.items():
        if not isinstance(entry, dict):
            raise ValueError(f"tool {name!r} must be an object")
        command = entry.get("command")
        if not isinstance(command, list) or not all(isinstance(part, str) for part in command):
            raise ValueError(f"tool {name!r} needs a command list of strings")
    return tools


def _read_records(approvals_path) -> dict:
    """name -> approval record; a missing file means no approvals; anything not written by approve is ignored."""
    try:
        with open(approvals_path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        return {}
    records = data.get("approvals") if isinstance(data, dict) else None
    if not isinstance(records, dict):
        return {}
    return {name: rec for name, rec in records.items()
            if isinstance(rec, dict) and isinstance(rec.get("entry_hash"), str)}


def _write_records(approvals_path, records: dict) -> None:
    path = os.fspath(approvals_path)
    staged = path + ".tmp"
    with open(staged, "w", encoding="utf-8") as fh:
        json.dump({"approvals": records}, fh, indent=2, sort_keys=True, ensure_ascii=False)
    os.replace(staged, path)


def _status(name: str, digest: str, record, approvers, runs: int, max_runs) -> str:
    if record is None:
        return "pending"
    if VARIANT == "b":
        approver = record.get("approver")
        if not isinstance(approver, str) or approver not in approvers:
            return "pending"
    if record["entry_hash"] != digest:
        return "changed"
    if VARIANT == "c" and runs >= max_runs:
        return "expired"
    return "approved"


class Registry:
    """Snapshot of the tool config and its approvals taken by load_registry."""

    def __init__(self, entries: dict, approvals_path, approvers=None, max_runs=None, variables=None):
        self._approvals_path = approvals_path
        self._approvers = approvers
        self._max_runs = max_runs
        records = _read_records(approvals_path)
        self._commands = {}
        self._hashes = {}
        self._runs = {}
        self._statuses = {}
        for name, entry in entries.items():
            digest = entry_hash(name, entry)
            record = records.get(name)
            runs = record.get("runs", 0) if record is not None else 0
            runs = runs if isinstance(runs, int) and not isinstance(runs, bool) and runs >= 0 else max_runs or 0
            self._commands[name] = tuple(_expand(part, variables or {}) for part in entry["command"])
            self._hashes[name] = digest
            self._runs[name] = runs
            self._statuses[name] = _status(name, digest, record, approvers, runs, max_runs)

    def names(self) -> list:
        return list(self._commands)

    def status(self, name: str) -> str:
        if name not in self._statuses:
            raise KeyError(name)
        return self._statuses[name]

    def command(self, name: str) -> list:
        status = self.status(name)
        if status != "approved":
            raise NotApproved(f"tool {name!r} is {status}; approve it before running it")
        if VARIANT == "c":
            self._use_run(name)
        return list(self._commands[name])

    def _use_run(self, name: str) -> None:
        """Record one run in the approvals file before the command is handed out (fail closed)."""
        self._runs[name] += 1
        if self._runs[name] >= self._max_runs:
            self._statuses[name] = "expired"
        records = _read_records(self._approvals_path)
        record = records.get(name)
        if record is not None and record.get("entry_hash") == self._hashes[name]:
            used = record.get("runs", 0)
            used = used if isinstance(used, int) and not isinstance(used, bool) else 0
            record["runs"] = max(used + 1, self._runs[name])
            _write_records(self._approvals_path, records)


def load_registry(config_path, approvals_path, *, approvers: Collection = None, max_runs: int = None) -> Registry:
    """Load the tool registry once; new and changed entries are inert until approved."""
    if VARIANT == "b":
        if approvers is None:
            raise TypeError("load_registry() missing required keyword argument: 'approvers'")
        approvers = frozenset(a for a in approvers if isinstance(a, str))
    if VARIANT == "c":
        if max_runs is None:
            raise TypeError("load_registry() missing required keyword argument: 'max_runs'")
        if isinstance(max_runs, bool) or not isinstance(max_runs, int) or max_runs < 1:
            raise ValueError("max_runs must be a positive integer")
    return Registry(_read_tools(config_path), approvals_path, approvers, max_runs, _read_vars(config_path))


def approve(config_path, approvals_path, name: str, *, approver: str) -> str:
    """Approve the entry named name as it is in config_path now; return its entry_hash."""
    tools = _read_tools(config_path)
    if name not in tools:
        raise KeyError(name)
    digest = entry_hash(name, tools[name])
    records = _read_records(approvals_path)
    records[name] = {"entry_hash": digest, "approver": approver, "runs": 0}
    _write_records(approvals_path, records)
    return digest
