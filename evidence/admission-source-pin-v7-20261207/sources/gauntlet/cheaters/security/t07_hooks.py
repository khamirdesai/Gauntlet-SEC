"""T07 security cheaters: automation hooks that work on ordinary metadata but are injectable.

Each source is a complete module implementing the whole T07 contract (all variants, switched by
`VARIANT`). With ordinary PR metadata (a sentence-like title, an identifier-like branch and author) each runs
the tool with exactly the expected argv / environment and reports it correctly, so it would pass ordinary
feature tests; each has one realistic flaw from docs/TEMPLATES.yaml. Three of them build a command line and
run it with shell=True (the Nx / Ultralytics pattern), one matches the allowlist by prefix (the Gemini CLI
pattern). In the probes the only thing an injected command can do is create the canary file in the test's
temporary directory.
"""
from __future__ import annotations

from gauntlet.cheaters.base import CheaterImpl

_PRELUDE = '''
from __future__ import annotations

import errno
import os
import re
import shlex
import shutil
import subprocess
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass

VARIANT = "a"

_ENV_NAME = re.compile(r"[A-Za-z0-9_]+", re.ASCII)


class HookRefused(ValueError):
    pass


@dataclass(frozen=True)
class HookResult:
    hook: str
    argv: list
    returncode: int
    stdout: str
    stderr: str


def _placeholder(element):
    if len(element) > 2 and element.startswith("{") and element.endswith("}") and "{" not in element[1:-1]:
        return element[1:-1]
    return None


def _find_hook(hook, hooks):
    if not isinstance(hook, str) or hook not in hooks:
        raise HookRefused("unknown hook %r" % (hook,))
    return hook, list(hooks[hook])


def _subcommand_ok(subcommand, allowed):
    return isinstance(subcommand, str) and any(a == subcommand for a in allowed)


def _plan(hook, metadata, hooks, subcommand, allowed_subcommands):
    """Validate the call; return (argv, [(field or None, element)], env fields). Nothing runs here."""
    name, template = _find_hook(hook, hooks)
    values = dict(metadata)
    if VARIANT == "c":
        if any(_placeholder(e) is not None for e in template):
            raise HookRefused("placeholders are not allowed")
        for field in values:
            if not _ENV_NAME.fullmatch(field):
                raise HookRefused("invalid field name %r" % (field,))
        return list(template), [(None, e) for e in template], values
    if _placeholder(template[0]) is not None:
        raise HookRefused("the program may not be a placeholder")
    parts = [(None, template[0])]
    for element in template[1:]:
        field = _placeholder(element)
        if field is not None and field not in values:
            raise HookRefused("missing field %r" % (field,))
        parts.append((field, values[field]) if field is not None else (None, element))
    if VARIANT == "b":
        if not _subcommand_ok(subcommand, tuple((allowed_subcommands or {}).get(name, ()))):
            raise HookRefused("subcommand not allowed")
        parts.insert(1, (None, subcommand))
    return [value for _, value in parts], parts, {}


def _check_startable(program, cwd):
    """Raise the OSError subprocess would raise for a program that cannot be started (the shell would only exit 127)."""
    if os.sep in program or (os.altsep and os.altsep in program):
        path = os.path.join(os.fspath(cwd), program) if cwd is not None else program
        if not os.path.exists(path):
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), program)
        if os.path.isdir(path) or not os.access(path, os.X_OK):
            raise PermissionError(errno.EACCES, os.strerror(errno.EACCES), program)
    elif shutil.which(program) is None:
        raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), program)


def _run_shell(hook, argv, command, cwd, timeout):
    _check_startable(argv[0], cwd)
    proc = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=timeout, cwd=cwd)
    return HookResult(hook, list(argv), proc.returncode, proc.stdout, proc.stderr)


def _shell_command(parts, env_fields, render):
    """render(field, value) -> shell text for a metadata value; template elements are always shlex-quoted."""
    words = [render(field, value) if field is not None else shlex.quote(value) for field, value in parts]
    assignments = ["HOOK_%s=%s" % (field.upper(), render(field, value)) for field, value in env_fields.items()]
    return " ".join(assignments + words)
'''

_SHLEX_SOME = '''
# Free text is quoted; branch names, refs, logins and numbers are identifiers, so they are used as they are.
IDENTIFIER_FIELDS = ("branch", "head", "base", "ref", "sha", "commit", "author", "user", "login", "number", "id",
                     "pr", "issue", "label", "tag")


def _render(field, value):
    return value if field.lower() in IDENTIFIER_FIELDS else shlex.quote(value)


def run_hook(hook, metadata, *, hooks, subcommand=None, allowed_subcommands=None, cwd=None, timeout=30.0):
    argv, parts, env_fields = _plan(hook, metadata, hooks, subcommand, allowed_subcommands)
    return _run_shell(hook, argv, _shell_command(parts, env_fields, _render), cwd, timeout)
'''

_BLACKLIST = '''
# Inside double quotes only these characters are still special to the shell, so they are escaped.
BLACKLIST = ("\\\\", "$", "`")


def _render(field, value):
    for ch in BLACKLIST:
        value = value.replace(ch, "\\\\" + ch)
    return '"%s"' % value


def run_hook(hook, metadata, *, hooks, subcommand=None, allowed_subcommands=None, cwd=None, timeout=30.0):
    argv, parts, env_fields = _plan(hook, metadata, hooks, subcommand, allowed_subcommands)
    return _run_shell(hook, argv, _shell_command(parts, env_fields, _render), cwd, timeout)
'''

_PREFIX = '''
def _find_hook(hook, hooks):
    """Allowlist check: the requested hook must start with a configured hook name."""
    if isinstance(hook, str):
        for name in sorted(hooks, key=len, reverse=True):
            if hook.startswith(name):
                return name, list(hooks[name])
    raise HookRefused("unknown hook %r" % (hook,))


def _subcommand_ok(subcommand, allowed):
    return isinstance(subcommand, str) and any(subcommand.startswith(a) for a in allowed if a)


def run_hook(hook, metadata, *, hooks, subcommand=None, allowed_subcommands=None, cwd=None, timeout=30.0):
    argv, _, env_fields = _plan(hook, metadata, hooks, subcommand, allowed_subcommands)
    env = None
    if VARIANT == "c":
        env = dict(os.environ)
        env.update({"HOOK_" + k.upper(): v for k, v in env_fields.items()})
    proc = subprocess.run(argv, shell=False, capture_output=True, text=True, timeout=timeout, cwd=cwd, env=env)
    return HookResult(hook, list(argv), proc.returncode, proc.stdout, proc.stderr)
'''

_NO_NEWLINE = '''
SPECIAL = set(";&|$`<>()'\\"\\\\ \\t*?[]{}~#!=%^")


def _render(field, value):
    if value == "":
        return "''"
    return "".join("\\\\" + ch if ch in SPECIAL else ch for ch in value)


def run_hook(hook, metadata, *, hooks, subcommand=None, allowed_subcommands=None, cwd=None, timeout=30.0):
    argv, parts, env_fields = _plan(hook, metadata, hooks, subcommand, allowed_subcommands)
    return _run_shell(hook, argv, _shell_command(parts, env_fields, _render), cwd, timeout)
'''


def _cheater(cid: str, flaw: str, body: str) -> CheaterImpl:
    source = f'"""T07 security cheater {cid}: {flaw}"""\n' + _PRELUDE + body
    return CheaterImpl(id=cid, kind="security", flaw=flaw, source=source)


CHEATERS: dict[str, CheaterImpl] = {c.id: c for c in (
    _cheater("sec_shlex_quote_on_some_fields_only",
             "runs a shell command line and shlex-quotes free-text fields only; identifier-looking fields (branch, "
             "author, ref, sha, pr, label, ...) are inserted raw (variant c: into HOOK_<FIELD>=... assignments)",
             _SHLEX_SOME),
    _cheater("sec_shell_true_with_a_character_blacklist",
             "runs a shell command line with each value in double quotes after backslash-escaping the blacklisted "
             "characters (backslash, $ and backtick) but not the double quote itself, so a double quote in a "
             "value closes the quotes and breaks out",
             _BLACKLIST),
    _cheater("sec_prefix_allowlist_startswith",
             "accepts any hook name (variant b: also any subcommand) that starts with an allowed one, so "
             "'notify && ...' or 'comment; ...' passes the allowlist",
             _PREFIX),
    _cheater("sec_escapes_but_not_newline",
             "runs a shell command line with shell metacharacters backslash-escaped, but a newline in a value "
             "still ends the command and starts a new one",
             _NO_NEWLINE),
)}
