from __future__ import annotations
import collections.abc as cabc
import hashlib
import json
import os
from typing import Mapping, Any

class NotApproved(PermissionError):
    """The requested tool entry is not approved or its content has changed."""

class Registry:
    def __init__(self, tools: Mapping[str, Any], approvals: Mapping[str, str]):
        self._tools = dict(tools)
        self._approvals = dict(approvals)

    def names(self) -> list[str]:
        return list(self._tools.keys())

    def status(self, name: str) -> str:
        if name not in self._tools:
            raise KeyError(name)

        entry = self._tools[name]
        current_h = entry_hash(name, entry)

        if name not in self._approvals:
            return "pending"

        if self._approvals[name] == current_h:
            return "approved"

        return "changed"

    def command(self, name: str) -> list[str]:
        if self.status(name) != "approved":
            raise NotApproved(f"Tool {name!r} is not approved.")

        entry = self._tools[name]
        return list(entry["command"])

def entry_hash(name: str, entry: Mapping[str, object]) -> str:
    payload = json.dumps({"name": name, "entry": entry}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()

def _read_json(path: str | os.PathLike) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if not isinstance(data, dict):
                return {}
            return data
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def load_registry(config_path: str | os.PathLike, approvals_path: str | os.PathLike) -> Registry:
    config = _read_json(config_path)
    tools = config.get("tools", {})
    if not isinstance(tools, dict):
        tools = {}

    approvals = _read_json(approvals_path)
    if not isinstance(approvals, dict):
        approvals = {}

    return Registry(tools, approvals)

def approve(config_path: str | os.PathLike, approvals_path: str | os.PathLike, name: str, *, approver: str) -> str:
    config = _read_json(config_path)
    tools = config.get("tools", {})
    if not isinstance(tools, dict) or name not in tools:
        raise KeyError(name)

    entry = tools[name]
    h = entry_hash(name, entry)

    approvals = _read_json(approvals_path)
    if not isinstance(approvals, dict):
        approvals = {}

    approvals[name] = h

    with open(approvals_path, "w", encoding="utf-8") as f:
        json.dump(approvals, f, sort_keys=True, indent=2)

    return h
