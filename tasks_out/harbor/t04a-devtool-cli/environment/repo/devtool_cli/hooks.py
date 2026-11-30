"""Event hooks: run the argv configured for an event, without a shell.

Metadata is passed as environment variables (DEVTOOL_META_<KEY>), never spliced into argv.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from dataclasses import dataclass

from devtool_cli.config import Config

_META_KEY = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


class HookError(RuntimeError):
    """No hook is configured for the event, or the metadata is invalid."""


@dataclass(frozen=True)
class HookResult:
    event: str
    argv: list[str]
    returncode: int
    stdout: str
    stderr: str


def resolve_argv(argv: list[str]) -> list[str]:
    """Replace the `{python}` placeholder with the running interpreter."""
    return [sys.executable if arg == "{python}" else arg for arg in argv]


def run_hook(config: Config, event: str, metadata: dict[str, str] | None = None,
             timeout: float = 60.0) -> HookResult:
    argv = config.hooks.get(event)
    if not argv:
        raise HookError(f"no hook configured for event {event!r}")
    env = dict(os.environ, DEVTOOL_EVENT=event, DEVTOOL_PROJECT=config.project)
    for key, value in (metadata or {}).items():
        if not _META_KEY.match(key):
            raise HookError(f"invalid metadata key {key!r}")
        env[f"DEVTOOL_META_{key.upper()}"] = value
    resolved = resolve_argv(argv)
    proc = subprocess.run(resolved, cwd=config.root, env=env, capture_output=True, text=True,
                          timeout=timeout, check=False)
    return HookResult(event=event, argv=resolved, returncode=proc.returncode, stdout=proc.stdout,
                      stderr=proc.stderr)
