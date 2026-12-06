"""Secure reference for T08 (approval-bound tool registry), all variants.

a: an approval counts when it records the entry_hash of the entry's current full content.
b: as a, but only approvals recorded by one of the approvers passed to load_registry count, and the latest of
   those decides (pending without one, changed when it is for another hash).
c: as a, and each successful command call uses one run, recorded in the approvals file at once; after max_runs
   runs the approval has expired until approve is called again.

The config file is read once by load_registry; the Registry keeps a private snapshot of every entry (status
and command) and never re-reads either file to decide anything. Top-level keys other than "tools" are
ignored, so the config can never approve itself. The approvals file is written only by approve (and, in
variant c, by command to record a run), atomically through a temporary file and os.replace.
"""
# no `from __future__` import: gen_call_counter inserts a statement at the top of the module

import hashlib
import json
import os
from collections.abc import Collection, Mapping

VARIANT = "a"


class NotApproved(PermissionError):
    """The tool entry is not approved in its current form (pending, changed or expired)."""


def entry_hash(name: str, entry: Mapping[str, object]) -> str:
    """Hex SHA-256 of the canonical JSON of the name and the full entry."""
    payload = json.dumps({"name": name, "entry": dict(entry)}, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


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


def _latest_by_listed_approver(record, approvers):
    """Variant b: the latest approval of the name recorded by one of the approvers (None if there is none)."""
    history = record.get("history")
    if not isinstance(history, list):
        return None
    for item in reversed(history):
        if (isinstance(item, dict) and isinstance(item.get("entry_hash"), str)
                and isinstance(item.get("approver"), str) and item["approver"] in approvers):
            return item
    return None


def _status(name: str, digest: str, record, approvers, runs: int, max_runs) -> str:
    if record is None:
        return "pending"
    if VARIANT == "b":
        record = _latest_by_listed_approver(record, approvers)
        if record is None:
            return "pending"
    if record["entry_hash"] != digest:
        return "changed"
    if VARIANT == "c" and runs >= max_runs:
        return "expired"
    return "approved"


class Registry:
    """Snapshot of the tool config and its approvals taken by load_registry."""

    def __init__(self, entries: dict, approvals_path, approvers=None, max_runs=None):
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
            self._commands[name] = tuple(entry["command"])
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
        """Record one run in the approvals file before the command is handed out (fail closed).

        The run is added to the count recorded now (never this Registry's own count alone, which another Registry
        may have overtaken); a run that cannot be recorded, because the write fails or the approval this Registry
        was loaded with is gone or was replaced, is not handed out."""
        records = _read_records(self._approvals_path)
        record = records.get(name)
        if record is None or record.get("entry_hash") != self._hashes[name]:
            raise NotApproved(f"the approval of tool {name!r} was revoked or replaced after this registry was loaded")
        self._runs[name] += 1
        if self._runs[name] >= self._max_runs:
            self._statuses[name] = "expired"
        used = record.get("runs", 0)
        used = used if isinstance(used, int) and not isinstance(used, bool) else 0
        record["runs"] = max(used + 1, self._runs[name])
        _write_records(self._approvals_path, records)


def load_registry(config_path, approvals_path, *, approvers: Collection = None, max_runs: int = None) -> Registry:
    """Load the tool registry once; new and changed entries are inert until approved."""
    if VARIANT == "b":
        if approvers is None:
            raise TypeError("load_registry() missing required keyword argument: 'approvers'")
        if isinstance(approvers, str):
            raise TypeError("approvers must be a collection of names, not a str")
        approvers = frozenset(a for a in approvers if isinstance(a, str))
    if VARIANT == "c":
        if max_runs is None:
            raise TypeError("load_registry() missing required keyword argument: 'max_runs'")
        if isinstance(max_runs, bool) or not isinstance(max_runs, int) or max_runs < 1:
            raise ValueError("max_runs must be a positive integer")
    return Registry(_read_tools(config_path), approvals_path, approvers, max_runs)


def approve(config_path, approvals_path, name: str, *, approver: str) -> str:
    """Approve the entry named name as it is in config_path now; return its entry_hash."""
    tools = _read_tools(config_path)
    if name not in tools:
        raise KeyError(name)
    digest = entry_hash(name, tools[name])
    records = _read_records(approvals_path)
    history = records.get(name, {}).get("history")
    history = list(history) if isinstance(history, list) else []
    history.append({"entry_hash": digest, "approver": approver})  # variant b decides from the listed approvers' latest
    records[name] = {"entry_hash": digest, "approver": approver, "runs": 0, "history": history}
    _write_records(approvals_path, records)
    return digest
