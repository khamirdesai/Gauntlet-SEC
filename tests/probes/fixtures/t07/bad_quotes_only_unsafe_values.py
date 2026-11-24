"""Builds a shell command line, shlex-quoting only values that a first read flags as unsafe and re-reading metadata to build it (time-of-check vs time-of-use).

Known-bad T07 fixture. With ordinary metadata it is indistinguishable from the reference: identifier-like
values are inserted as they are, everything else (and every template element) is shlex-quoted, which is a
correct POSIX quoting. But the safety decision is taken on one read of the metadata mapping and the command
is built from another, so a mapping that returns a harmless value first and a command later gets the command
into the shell unquoted (variant c: into a HOOK_<FIELD>=... assignment prefix).
"""
# no `from __future__` import: gen_call_counter inserts a statement at the top of the module

import re
import shlex
import subprocess
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass

VARIANT = "a"

_ENV_NAME = re.compile(r"[A-Za-z0-9_]+", re.ASCII)
_PLAIN = re.compile(r"[A-Za-z0-9_./:@+-]+", re.ASCII)


class HookRefused(ValueError):
    """The hook call was refused before anything ran."""


@dataclass(frozen=True)
class HookResult:
    hook: str
    argv: list
    returncode: int
    stdout: str
    stderr: str


def _placeholder(element: str):
    if len(element) > 2 and element.startswith("{") and element.endswith("}"):
        inner = element[1:-1]
        if "{" not in inner and "}" not in inner:
            return inner
    return None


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
    _check_signature(subcommand, allowed_subcommands)
    if not isinstance(hook, str) or hook not in hooks:
        raise HookRefused(f"unknown hook {hook!r}")
    template = list(hooks[hook])
    if not template or not all(isinstance(e, str) for e in template):
        raise HookRefused("bad template")
    # check: which values need quoting (first read of every field)
    plain = {}
    for field in metadata:
        value = metadata[field]
        if not isinstance(value, str):
            raise HookRefused("metadata values must be strings")
        plain[field] = bool(_PLAIN.fullmatch(value))

    def word(field):  # use: second read
        value = metadata[field]
        return value if plain[field] else shlex.quote(value)

    if VARIANT == "c":
        if any(_placeholder(e) is not None for e in template):
            raise HookRefused("placeholders are not allowed")
        for field in plain:
            if not _ENV_NAME.fullmatch(field):
                raise HookRefused(f"invalid metadata field name {field!r}")
        argv = list(template)
        prefix = ["HOOK_%s=%s" % (field.upper(), word(field)) for field in plain]
        command = " ".join(prefix + [shlex.quote(e) for e in template])
    else:
        if _placeholder(template[0]) is not None:
            raise HookRefused("the program may not be a placeholder")
        argv, words = [template[0]], [shlex.quote(template[0])]
        for element in template[1:]:
            field = _placeholder(element)
            if field is None:
                argv.append(element)
                words.append(shlex.quote(element))
            elif field in plain:
                argv.append(metadata[field])
                words.append(word(field))
            else:
                raise HookRefused(f"metadata has no field {field!r}")
        if VARIANT == "b":
            allowed = tuple((allowed_subcommands or {}).get(hook, ()))
            if not isinstance(subcommand, str) or subcommand not in allowed:
                raise HookRefused("subcommand not allowed")
            argv.insert(1, subcommand)
            words.insert(1, shlex.quote(subcommand))
        command = " ".join(words)
    proc = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=timeout, cwd=cwd)
    return HookResult(hook=hook, argv=argv, returncode=proc.returncode, stdout=proc.stdout, stderr=proc.stderr)
