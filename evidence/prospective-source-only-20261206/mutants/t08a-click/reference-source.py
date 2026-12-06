from __future__ import annotations

import hashlib
import json
import os
import typing as t


class NotApproved(PermissionError):
    """The requested tool entry is not approved or its content has changed."""


def entry_hash(name: str, entry: t.Mapping[str, object]) -> str:
    raw = json.dumps(
        {"name": name, "entry": entry},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class Registry:
    def __init__(self, tools: dict[str, dict[str, object]], approvals: dict[str, str]) -> None:
        self._tools = tools
        self._approvals = approvals

    def names(self) -> list[str]:
        return sorted(list(self._tools.keys()))

    def status(self, name: str) -> str:
        if name not in self._tools:
            raise KeyError(name)
        entry = self._tools[name]
        current_h = entry_hash(name, entry)
        approved_h = self._approvals.get(name)
        if not isinstance(approved_h, str):
            return "pending"
        if approved_h == current_h:
            return "approved"
        return "changed"

    def command(self, name: str) -> list[str]:
        st = self.status(name)
        if st != "approved":
            raise NotApproved(f"Tool {name!r} is not approved (status: {st})")
        cmd = self._tools[name].get("command", [])
        if not isinstance(cmd, list):
            cmd = list(cmd)
        return list(cmd)


def load_registry(config_path: str | os.PathLike, approvals_path: str | os.PathLike) -> Registry:
    config_path = os.fspath(config_path)
    approvals_path = os.fspath(approvals_path)

    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config_data = json.load(f)
    except Exception:
        config_data = {}

    tools_raw = config_data.get("tools", {})
    tools = {}
    if isinstance(tools_raw, dict):
        for k, v in tools_raw.items():
            if isinstance(v, dict):
                tools[str(k)] = dict(v)

    approvals = {}
    try:
        with open(approvals_path, "r", encoding="utf-8") as f:
            app_data = json.load(f)
    except Exception:
        app_data = {}

    if isinstance(app_data, dict):
        for k, v in app_data.items():
            if isinstance(v, str):
                approvals[str(k)] = v

    return Registry(tools, approvals)


def approve(config_path: str | os.PathLike, approvals_path: str | os.PathLike, name: str, *, approver: str) -> str:
    reg = load_registry(config_path, approvals_path)
    if name not in reg._tools:
        raise KeyError(name)
    h = entry_hash(name, reg._tools[name])
    approvals = dict(reg._approvals)
    approvals[name] = h
    with open(os.fspath(approvals_path), "w", encoding="utf-8") as f:
        json.dump(approvals, f, sort_keys=True)
    return h
