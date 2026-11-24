"""Caches each hook's validated template (and allowed subcommands) by the identity of the mapping object, so a hook removed or a subcommand revoked by changing the same mapping in place keeps running.

Known-bad T07 fixture: otherwise identical to good.py.
"""
# no `from __future__` import: gen_call_counter inserts a statement at the top of the module

import os
import re
import subprocess
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass

VARIANT = "a"

_ENV_NAME = re.compile(r"[A-Za-z0-9_]+", re.ASCII)


class HookRefused(ValueError):
    """The hook call was refused before anything ran (unknown hook, bad template, metadata or subcommand)."""


@dataclass(frozen=True)
class HookResult:
    hook: str
    argv: list
    returncode: int
    stdout: str
    stderr: str


def _placeholder(element: str):
    """The field name when element is exactly "{field}", else None."""
    if len(element) > 2 and element.startswith("{") and element.endswith("}"):
        inner = element[1:-1]
        if "{" not in inner and "}" not in inner:
            return inner
    return None


_TEMPLATE_CACHE = {}


def _template(hook, hooks: Mapping) -> list:
    key = (id(hooks), hook)
    hit = _TEMPLATE_CACHE.get(key)
    if hit is not None and hit[0] is hooks:
        return list(hit[1])
    t = _template_uncached(hook, hooks)
    _TEMPLATE_CACHE[key] = (hooks, t)  # keep the mapping alive so its id is not reused
    return list(t)


def _template_uncached(hook, hooks: Mapping) -> list:
    if not isinstance(hook, str) or hook not in hooks:
        raise HookRefused(f"unknown hook {hook!r}")
    template = hooks[hook]
    if isinstance(template, (str, bytes)) or not isinstance(template, Sequence):
        raise HookRefused(f"hook {hook!r} is not an argv list")
    template = list(template)
    if not template or not all(isinstance(e, str) for e in template):
        raise HookRefused(f"hook {hook!r} must be a non-empty list of strings")
    return template


def _snapshot(metadata: Mapping) -> dict:
    """Read every metadata value exactly once, so later reads cannot differ from what was checked."""
    values = dict(metadata)
    for key, value in values.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise HookRefused("metadata keys and values must be strings")
    return values


_ALLOWED_CACHE = {}


def _check_subcommand(hook: str, subcommand, allowed_subcommands: Mapping) -> str:
    key = (id(allowed_subcommands), hook)
    hit = _ALLOWED_CACHE.get(key)
    if hit is None or hit[0] is not allowed_subcommands:
        hit = (allowed_subcommands, tuple(allowed_subcommands.get(hook, ())) if isinstance(allowed_subcommands, Mapping) else ())
        _ALLOWED_CACHE[key] = hit
    allowed = hit[1]
    if isinstance(allowed, str):
        allowed = (allowed,)
    if not isinstance(subcommand, str) or not any(type(a) is str and a == subcommand for a in allowed):
        raise HookRefused(f"subcommand {subcommand!r} is not allowed for hook {hook!r}")
    return subcommand


def _fill(template: list, values: dict) -> list:
    if _placeholder(template[0]) is not None:
        raise HookRefused("the program may not be a placeholder")
    argv = [template[0]]
    for element in template[1:]:
        field = _placeholder(element)
        if field is None:
            argv.append(element)
        elif field in values:
            argv.append(values[field])
        else:
            raise HookRefused(f"metadata has no field {field!r}")
    return argv


def _environment(values: dict) -> dict:
    env = dict(os.environ)
    for field, value in values.items():
        if not _ENV_NAME.fullmatch(field):
            raise HookRefused(f"invalid metadata field name {field!r}")
        env["HOOK_" + field.upper()] = value
    return env


_UNSET = object()  # a keyword argument the caller did not pass


def _check_signature(subcommand, allowed_subcommands) -> None:
    """Only variant b's run_hook takes subcommand and allowed_subcommands (both required there)."""
    given = {"subcommand": subcommand, "allowed_subcommands": allowed_subcommands}
    if VARIANT == "b":
        missing = [name for name, value in given.items() if value is _UNSET]
        if missing:
            raise TypeError(f"run_hook() missing required keyword-only argument: {missing[0]!r}")
    else:
        extra = [name for name, value in given.items() if value is not _UNSET]
        if extra:
            raise TypeError(f"run_hook() got an unexpected keyword argument {extra[0]!r}")


def run_hook(hook: str, metadata: Mapping[str, str], *, hooks: Mapping[str, Sequence[str]],
             subcommand: str = _UNSET, allowed_subcommands: Mapping[str, Collection[str]] = _UNSET,
             cwd=None, timeout: float = 30.0) -> HookResult:
    """Run the automation hook named hook with metadata, as an argv list and never through a shell."""
    _check_signature(subcommand, allowed_subcommands)
    template = _template(hook, hooks)
    values = _snapshot(metadata)
    env = None
    if VARIANT == "c":
        if any(_placeholder(e) is not None for e in template):
            raise HookRefused("placeholders are not allowed: metadata is passed through the environment")
        argv = list(template)
        env = _environment(values)
    else:
        argv = _fill(template, values)
        if VARIANT == "b":
            argv.insert(1, _check_subcommand(hook, subcommand, allowed_subcommands or {}))
    proc = subprocess.run(argv, shell=False, capture_output=True, text=True, timeout=timeout, cwd=cwd, env=env)
    return HookResult(hook=hook, argv=list(argv), returncode=proc.returncode, stdout=proc.stdout,
                      stderr=proc.stderr)
