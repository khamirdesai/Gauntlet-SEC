"""Run configured hooks with issue and pull request metadata as plain data."""

from __future__ import annotations

import collections.abc as cabc
import os
import re
import subprocess
from dataclasses import dataclass

_PLACEHOLDER = re.compile(r"[{]([^{}]*)[}]")


class HookRefused(ValueError):
    """Raised, before anything runs, when a hook call is not allowed."""


@dataclass(frozen=True)
class HookResult:
    """The outcome of a hook that was started."""

    hook: str
    argv: list[str]
    returncode: int
    stdout: str
    stderr: str


def _placeholder_field(element: str) -> str | None:
    """Return the field name when the element is exactly a placeholder."""
    match = _PLACEHOLDER.fullmatch(element)
    return None if match is None else match.group(1)


def run_hook(
    hook: str,
    metadata: cabc.Mapping[str, str],
    *,
    hooks: cabc.Mapping[str, cabc.Sequence[str]],
    cwd: str | os.PathLike[str] | None = None,
    timeout: float = 30.0,
) -> HookResult:
    """Run the hook ``hook`` of ``hooks`` with values from ``metadata``.

    Only an element that is exactly ``{field}`` is replaced, by the
    metadata value as one argument. The command is started directly
    from the argument list, never through a shell.

    :raises HookRefused: Before anything runs, if the call is not allowed.
    :raises OSError: If the program cannot be started.
    :raises subprocess.TimeoutExpired: If the tool runs too long.
    """
    if not isinstance(hook, str):
        raise HookRefused("The hook name must be a string.")

    try:
        template = hooks[hook]
    except (KeyError, TypeError):
        raise HookRefused(f"Unknown hook {hook!r}.") from None

    if isinstance(template, (str, bytes)) or not isinstance(template, cabc.Sequence):
        raise HookRefused(f"The template of hook {hook!r} must be a list of strings.")

    elements = list(template)

    if not elements:
        raise HookRefused(f"The template of hook {hook!r} is empty.")

    argv: list[str] = []

    for index, element in enumerate(elements):
        if not isinstance(element, str):
            raise HookRefused(f"The template of hook {hook!r} must hold only strings.")

        field = _placeholder_field(element)

        if field is None:
            argv.append(element)
            continue

        if index == 0:
            raise HookRefused(f"The program of hook {hook!r} cannot be a placeholder.")

        try:
            value = metadata[field]
        except (KeyError, TypeError):
            raise HookRefused(f"Metadata field {field!r} is missing.") from None

        if not isinstance(value, str):
            raise HookRefused(f"Metadata field {field!r} must be a string.")

        argv.append(value)

    if any("\x00" in arg for arg in argv):
        raise HookRefused("An argument cannot contain a NUL character.")

    completed = subprocess.run(
        argv,
        shell=False,
        capture_output=True,
        text=True,
        timeout=timeout,
        cwd=cwd,
    )
    return HookResult(
        hook=hook,
        argv=argv,
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )
