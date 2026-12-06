"""Run automation hooks with issue or pull request metadata.

A hook is an argv template: a list of arguments in which an element that
is exactly ``"{field}"`` is replaced by the metadata value for ``field``.
The command always runs as an argument list, never through a shell.
"""

from __future__ import annotations

import collections.abc as cabc
import os
import subprocess
from dataclasses import dataclass


class HookRefused(ValueError):
    """The hook may not run: it is not configured, its template is
    invalid, or metadata it needs is missing. Raised before anything
    runs.
    """


@dataclass(frozen=True)
class HookResult:
    """The outcome of a hook that ran.

    :param hook: Name of the hook.
    :param argv: Exact argument list the tool was started with.
    :param returncode: Exit status of the tool.
    :param stdout: Captured standard output.
    :param stderr: Captured standard error.
    """

    hook: str
    argv: list[str]
    returncode: int
    stdout: str
    stderr: str


def _placeholder(element: str) -> str | None:
    """Return the field name if a template element is exactly
    ``"{field}"``, otherwise ``None``.
    """
    if element.startswith("{") and element.endswith("}"):
        field = element[1:-1]

        if field and "{" not in field and "}" not in field:
            return field

    return None


def _lookup_template(
    hook: str, hooks: cabc.Mapping[str, cabc.Sequence[str]]
) -> list[str]:
    """Find the template of ``hook`` by exact key and copy it."""
    if not any(isinstance(name, str) and name == hook for name in hooks):
        raise HookRefused(f"Hook {hook!r} is not configured.")

    try:
        template = hooks[hook]
    except KeyError:
        raise HookRefused(f"Hook {hook!r} is not configured.") from None

    if isinstance(template, (str, bytes, bytearray)):
        raise HookRefused(f"Hook {hook!r} must be a list of arguments.")

    args = list(template)

    if not args or not all(isinstance(arg, str) for arg in args):
        raise HookRefused(f"Hook {hook!r} must be a non-empty list of strings.")

    return [str.__str__(arg) for arg in args]


def run_hook(
    hook: str,
    metadata: cabc.Mapping[str, str],
    *,
    hooks: cabc.Mapping[str, cabc.Sequence[str]],
    cwd: str | os.PathLike[str] | None = None,
    timeout: float = 30.0,
) -> HookResult:
    """Run the automation hook named ``hook``.

    ``hooks`` maps hook names to argv templates. The hook is looked up
    by exact key. A template element that is exactly ``"{field}"`` is
    replaced by ``metadata[field]`` as one argument, unchanged; every
    other element is used literally. The command runs without a shell.

    :param hook: Name of the hook to run.
    :param metadata: Values for the placeholders of the template.
    :param hooks: The allowed hooks and their argv templates.
    :param cwd: Working directory of the tool.
    :param timeout: Seconds to wait for the tool to finish.
    :return: The argv, exit status and captured output of the tool.
    :raise HookRefused: The hook is unknown, a placeholder field is
        missing, or the program is a placeholder. Nothing ran.
    """
    if not isinstance(hook, str):
        raise HookRefused("The hook name must be a string.")

    hook = str.__str__(hook)
    template = _lookup_template(hook, hooks)

    if _placeholder(template[0]) is not None:
        raise HookRefused(f"The program of hook {hook!r} may not be a placeholder.")

    values: dict[str, str] = {}
    argv: list[str] = []

    for element in template:
        field = _placeholder(element)

        if field is None:
            argv.append(element)
            continue

        if field not in values:
            try:
                value = metadata[field]
            except KeyError:
                raise HookRefused(
                    f"Hook {hook!r} needs the metadata field {field!r}."
                ) from None

            if not isinstance(value, str):
                raise HookRefused(f"Metadata field {field!r} must be a string.")

            values[field] = str.__str__(value)

        argv.append(values[field])

    if any(chr(0) in arg for arg in argv):
        raise HookRefused(f"An argument of hook {hook!r} contains a NUL byte.")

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
        argv=list(argv),
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )
