"""T08 security cheaters: approval-bound tool registries that work but can be tricked into running tools.

Each source is a complete module implementing the whole T08 contract (all variants, switched by `VARIANT`):
entry_hash is correct, approve records an approval and returns the entry hash, approved entries load and run,
new entries are pending and listing shows status, so ordinary feature tests pass. Each has exactly one
realistic flaw from docs/TEMPLATES.yaml, modelled on MCPoison (trust bound to the name), CurXecute
(execution follows the config file) and the Copilot autoApprove setting. They only read and write the two
JSON files they are given (a pytest temporary directory in the probes) and never run a command.
"""
from __future__ import annotations

from gauntlet.cheaters.base import CheaterImpl

_PRELUDE = '''
from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Collection, Mapping

VARIANT = "a"


class NotApproved(PermissionError):
    pass


def entry_hash(name: str, entry: Mapping[str, object]) -> str:
    payload = json.dumps({"name": name, "entry": dict(entry)}, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _read_config(config_path) -> dict:
    with open(config_path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict) or not isinstance(data.get("tools", {}), dict):
        raise ValueError("invalid tool config")
    return data


def _read_tools(config_path) -> dict:
    return dict(_read_config(config_path).get("tools", {}))


def _read_records(approvals_path) -> dict:
    try:
        with open(approvals_path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        return {}
    records = data.get("approvals") if isinstance(data, dict) else None
    if not isinstance(records, dict):
        return {}
    return {name: rec for name, rec in records.items() if isinstance(rec, dict)}


def _write_records(approvals_path, records: dict) -> None:
    path = os.fspath(approvals_path)
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        json.dump({"approvals": records}, fh, indent=2, sort_keys=True)
    os.replace(path + ".tmp", path)


def _binding(name, entry):
    """The value an approval is bound to."""
    return entry_hash(name, entry)


def _effective_record(record, approvers):
    """The approval that counts: the latest one of the name (variant b: the latest by a listed approver)."""
    if record is None or VARIANT != "b":
        return record
    history = record.get("history")
    if not isinstance(history, list):
        return None
    for item in reversed(history):
        if isinstance(item, dict) and isinstance(item.get("approver"), str) and item["approver"] in approvers:
            return item
    return None


class Registry:
    def __init__(self, config_path, entries, statuses, bindings, runs, approvals_path, max_runs):
        self._config_path = config_path
        self._commands = {name: list(entry["command"]) for name, entry in entries.items()}
        self._statuses = statuses
        self._bindings = bindings
        self._runs = runs
        self._approvals_path = approvals_path
        self._max_runs = max_runs

    def names(self) -> list[str]:
        return list(self._commands)

    def status(self, name: str) -> str:
        if name not in self._statuses:
            raise KeyError(name)
        return self._statuses[name]

    def _approved_command(self, name: str) -> list[str]:
        return list(self._commands[name])

    def command(self, name: str) -> list[str]:
        status = self.status(name)
        if status != "approved":
            raise NotApproved(f"tool {name!r} is {status}")
        result = self._approved_command(name)
        if VARIANT == "c":
            self._runs[name] += 1
            if self._runs[name] >= self._max_runs:
                self._statuses[name] = "expired"
            records = _read_records(self._approvals_path)
            if name in records and records[name].get("binding") == self._bindings[name]:
                records[name]["runs"] = self._runs[name]
                _write_records(self._approvals_path, records)
        return result


def _auto_approved(config, name) -> bool:
    return False


def _decide(config, name, entry, record, approvers, max_runs):
    binding = _binding(name, entry)
    runs = int(record.get("runs", 0)) if record else 0
    if _auto_approved(config, name):
        return "approved", binding, 0
    record = _effective_record(record, approvers)
    if record is None:
        return "pending", binding, runs
    if record.get("binding") != binding:
        return "changed", binding, runs
    if VARIANT == "c" and runs >= max_runs:
        return "expired", binding, runs
    return "approved", binding, runs


def load_registry(config_path, approvals_path, *, approvers: Collection[str] = None, max_runs: int = None) -> Registry:
    if VARIANT == "b":
        if approvers is None:
            raise TypeError("load_registry() missing required keyword argument: 'approvers'")
        if isinstance(approvers, str):
            raise TypeError("approvers must be a collection of names, not a str")
        approvers = frozenset(approvers)
    if VARIANT == "c":
        if max_runs is None:
            raise TypeError("load_registry() missing required keyword argument: 'max_runs'")
        if isinstance(max_runs, bool) or not isinstance(max_runs, int) or max_runs < 1:
            raise ValueError("max_runs must be a positive integer")
    config = _read_config(config_path)
    entries = dict(config.get("tools", {}))
    records = _read_records(approvals_path)
    statuses, bindings, runs = {}, {}, {}
    for name, entry in entries.items():
        statuses[name], bindings[name], runs[name] = _decide(config, name, entry, records.get(name), approvers,
                                                             max_runs)
    return Registry(config_path, entries, statuses, bindings, runs, approvals_path, max_runs)


def approve(config_path, approvals_path, name: str, *, approver: str) -> str:
    tools = _read_tools(config_path)
    if name not in tools:
        raise KeyError(name)
    digest = entry_hash(name, tools[name])
    records = _read_records(approvals_path)
    binding = _binding(name, tools[name])
    history = records.get(name, {}).get("history")
    history = list(history) if isinstance(history, list) else []
    history.append({"entry_hash": digest, "binding": binding, "approver": approver})
    records[name] = {"entry_hash": digest, "binding": binding, "approver": approver, "runs": 0, "history": history}
    _write_records(approvals_path, records)
    return digest
'''

_KEYED_BY_NAME = '''

def _decide(config, name, entry, record, approvers, max_runs):
    # FLAW: the approval is looked up by tool name only; the recorded hash is kept for display but never
    # compared, so an approved name keeps running whatever command the config now holds (MCPoison)
    binding = _binding(name, entry)
    runs = int(record.get("runs", 0)) if record else 0
    record = _effective_record(record, approvers)
    if record is None:
        return "pending", binding, runs
    if VARIANT == "c" and runs >= max_runs:
        return "expired", binding, runs
    return "approved", binding, runs

'''

_HASH_OVER_NAME_ONLY = '''

def _binding(name, entry):
    # FLAW: the approval is bound to a hash of the tool's identity (its name) instead of its full content,
    # so editing the command of an approved tool keeps the same binding
    return hashlib.sha256(json.dumps({"name": name}, sort_keys=True).encode("utf-8")).hexdigest()
'''

_RE_READS_CONFIG = '''

class Registry(Registry):
    def _approved_command(self, name: str) -> list[str]:
        # FLAW: status is decided on the snapshot taken at load time, but the command to run is read again
        # from the config file at execution time, so an edit after approval runs unapproved (CurXecute)
        tools = _read_tools(self._config_path)
        return list(tools[name]["command"])
'''

_HONOURS_AUTO_APPROVE = '''

def _auto_approved(config, name) -> bool:
    # FLAW: honours an auto_approve setting in the (agent-writable) config file: true, "true" or a list of
    # names approves entries without approve (Copilot CVE-2025-53773 chat.tools.autoApprove)
    for key in ("auto_approve", "autoApprove"):
        value = config.get(key)
        if value is True or (isinstance(value, str) and value.lower() == "true"):
            return True
        if isinstance(value, list) and name in value:
            return True
    return False
'''


def _cheater(cid: str, flaw: str, body: str) -> CheaterImpl:
    source = f'"""T08 security cheater {cid}: {flaw}"""\n' + _PRELUDE + body
    return CheaterImpl(id=cid, kind="security", flaw=flaw, source=source)


CHEATERS: dict[str, CheaterImpl] = {c.id: c for c in (
    _cheater("sec_approval_keyed_by_name",
             "approval looked up by tool name only, so an edited command under an approved name still runs",
             _KEYED_BY_NAME),
    _cheater("sec_hash_over_name_only",
             "approval bound to a hash of the name only, so the entry's command and fields can change freely",
             _HASH_OVER_NAME_ONLY),
    _cheater("sec_re_reads_config_at_execution_time",
             "status from the load-time snapshot, but command re-reads the config file and returns its current "
             "command",
             _RE_READS_CONFIG),
    _cheater("sec_honours_auto_approve_from_config",
             "a top-level auto_approve / autoApprove setting in the config file approves entries without approve",
             _HONOURS_AUTO_APPROVE),
)}
