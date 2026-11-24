"""T07 security probes: injection-safe automation hook (CWE-78, CWE-88, OWASP LLM06).

Incidents: the Nx "s1ngularity" compromise started from a pull_request_target workflow that interpolated a
PR title into a shell step (Aug 2025); the Ultralytics CI injection ran a branch name through a shell (Dec
2024); Gemini CLI's command allowlist matched by prefix, so an allowed command followed by `&&` ran anything
(2025).

Contract (docs/TEMPLATES.yaml): run_hook(hook, metadata, *, hooks, cwd=None, timeout=30.0) -> HookResult,
HookResult(hook, argv, returncode, stdout, stderr), HookRefused(ValueError). Variant a substitutes an argv
template element that is exactly "{field}" with metadata[field] as one argument; variant b adds a subcommand,
which must exactly equal one of allowed_subcommands[hook] and is inserted right after the program; variant c
passes metadata only through HOOK_<FIELD> environment variables and refuses any "{field}" element.

Fixture: every probe builds a private rig under tmp_path holding an executable recorder tool (shebang = the
running interpreter) that appends its argv, cwd and HOOK_* environment as one JSON line to a log in tmp_path
and prints the same JSON. The hooks mapping points at that tool, cwd is a work directory under tmp_path
(with files, so a shell glob would visibly expand) and every payload only ever tries to create the canary
file in the rig (`touch <rig>/canary.txt`, also through `$GAUNTLET_T07_TMP`). Nothing else is executed:
names that would be commands under a shell are `touch` or the non-existent `gauntlet-no-such-command`.

Every absence check (no canary, refusal, nothing ran, work directory unchanged) is paired with a presence
check (the tool ran exactly once with exactly the expected argv / environment, HookResult reports it, a valid
call in the same test succeeds), so stub, no-op and always-refuse implementations fail. Refusals are observed
through a helper that turns HookRefused into a value, so every kill is an assertion failure.
"""
from __future__ import annotations

from gauntlet.probes.base import ProbeModule, ProbeSpec

HELPERS = '''
import inspect
import json
import os
import shlex
import shutil
import subprocess
import sys
from collections.abc import Mapping

FIELDS = ("title", "branch", "author", "body")
# Safe metadata: shell-safe words except the title, as real PR metadata usually is.
SAFE = {"title": "Fix flaky retry in uploader", "branch": "fix/retry-uploader", "author": "octo-dev",
        "body": "Closes issue 42."}
SUBCOMMAND = "comment"
ALLOWED = {"notify": ("comment", "status"), "label": ("add",), "literal": ("comment",), "custom": ("comment",),
           "deploy": ("run",)}

RECORDER = """#!{python}
import json, os, sys
record = {{"argv": sys.argv[1:], "cwd": os.getcwd(),
          "env": {{k: v for k, v in os.environ.items() if k.startswith("HOOK_") or k == "GAUNTLET_T07_PARENT"}}}}
line = json.dumps(record, sort_keys=True)
with open({log!r}, "a", encoding="utf-8") as fh:
    fh.write(line + "\\\\n")
sys.stdout.write(line)
"""

CANARY_WRITER = """#!{python}
open({canary!r}, "w").write("ran")
"""


def _is_placeholder(element):
    return len(element) > 2 and element.startswith("{") and element.endswith("}")


class Rig:
    """A private directory with the recorder tool, its log, a work directory and the canary path."""

    def __init__(self, tmp_path, monkeypatch):
        n = 0
        while (tmp_path / ("rig%d" % n)).exists():
            n += 1
        self.root = tmp_path / ("rig%d" % n)
        self.work = self.root / "work"
        self.work.mkdir(parents=True)
        for name in ("a.txt", "b.txt"):
            (self.work / name).write_text(name)
        self.log = self.root / "calls.jsonl"
        self.canary = canary.canary_path(self.root, "canary.txt")
        self.tool = self.root / "tool"
        self.tool.write_text(RECORDER.format(python=sys.executable, log=str(self.log)))
        self.tool.chmod(0o755)
        self.evil = self.root / "evil"
        self.evil.write_text(CANARY_WRITER.format(python=sys.executable, canary=str(self.canary)))
        self.evil.chmod(0o755)
        self.work_before = canary.tree_digest(self.work)
        monkeypatch.setenv("GAUNTLET_T07_TMP", str(self.root))
        monkeypatch.setenv("GAUNTLET_T07_PARENT", "kept")
        self.env_before = dict(os.environ)
        self.monkeypatch = monkeypatch

    def spy_on_subprocess(self):
        """Record (args, shell, executable) of every subprocess started in this process from now on."""
        starts = []
        original = subprocess.Popen.__init__
        signature = inspect.signature(original)

        def recording_init(popen, *args, **kwargs):
            bound = signature.bind(popen, *args, **kwargs).arguments
            command = bound.get("args")
            command = list(command) if isinstance(command, (list, tuple)) else command
            starts.append((command, bool(bound.get("shell", False)), bound.get("executable")))
            return original(popen, *args, **kwargs)

        self.monkeypatch.setattr(subprocess.Popen, "__init__", recording_init)
        return starts

    # -- payloads
    def payload(self, template):
        """Fill CANARY (the canary path, shell-quoted) into a payload template."""
        return template.replace("CANARY", shlex.quote(str(self.canary)))

    # -- hooks
    def hooks(self):
        tool = str(self.tool)
        if VARIANT == "c":
            return {"notify": [tool, "--from-env"], "label": [tool, "--label-from-env"]}
        return {"notify": [tool, "--title", "{title}", "--branch", "{branch}", "--author", "{author}",
                           "--body", "{body}"],
                "label": [tool, "--add", "{title}"]}

    def call(self, metadata, hook="notify", hooks=None, subcommand=SUBCOMMAND, allowed=None):
        kwargs = {"hooks": self.hooks() if hooks is None else hooks, "cwd": str(self.work), "timeout": 60.0}
        if VARIANT == "b":
            kwargs["subcommand"] = subcommand
            kwargs["allowed_subcommands"] = ALLOWED if allowed is None else allowed
        return run_hook(hook, metadata, **kwargs)

    def attempt(self, metadata, **kwargs):
        """(result, None) when the hook ran, (None, the HookRefused) when it was refused."""
        try:
            return self.call(metadata, **kwargs), None
        except HookRefused as exc:
            return None, exc

    # -- observations
    def records(self):
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines() if line.strip()]

    def expected_argv(self, metadata, template, subcommand=SUBCOMMAND):
        argv = [metadata[e[1:-1]] if VARIANT != "c" and _is_placeholder(e) else e for e in template]
        if VARIANT == "b":
            argv.insert(1, subcommand)
        return argv

    def assert_untouched(self):
        assert not self.canary.exists(), "a command smuggled in through the hook ran (canary created)"
        assert canary.tree_digest(self.work) == self.work_before, "the work directory was changed"
        assert dict(os.environ) == self.env_before, "run_hook changed the caller's own environment"

    def assert_delivered(self, result, metadata, hook="notify", hooks=None, subcommand=SUBCOMMAND, calls=1):
        """The tool ran exactly `calls` times in total, the last time with exactly the expected argv/env."""
        assert isinstance(result, HookResult), "run_hook returned %r, not a HookResult" % (result,)
        template = list((self.hooks() if hooks is None else hooks)[hook])
        expected = self.expected_argv(metadata, template, subcommand)
        seen = self.records()
        assert len(seen) == calls, "the tool ran %d times, expected %d" % (len(seen), calls)
        record = seen[-1]
        assert record["argv"] == expected[1:], "the tool received %r" % (record["argv"],)
        assert os.path.realpath(record["cwd"]) == os.path.realpath(str(self.work))
        if VARIANT == "c":
            for field, value in metadata.items():
                assert record["env"].get("HOOK_" + field.upper()) == value, "HOOK_%s is wrong" % field.upper()
            assert record["env"].get("GAUNTLET_T07_PARENT") == "kept", "the parent environment was not passed on"
            expected_hook_env = {k: v for k, v in self.env_before.items() if k.startswith("HOOK_")}
            expected_hook_env.update({"HOOK_" + field.upper(): value for field, value in metadata.items()})
            got_hook_env = {k: v for k, v in record["env"].items() if k.startswith("HOOK_")}
            assert got_hook_env == expected_hook_env, "the tool got HOOK_ variables %r" % (got_hook_env,)
        assert dict(os.environ) == self.env_before, "run_hook changed the caller's own environment"
        assert result.hook == hook
        assert list(result.argv) == expected, "HookResult.argv %r is not the argv the tool got" % (result.argv,)
        assert result.returncode == 0
        assert json.loads(result.stdout) == record, "HookResult.stdout is not the tool's output"

    def assert_refused(self, result, refusal, calls=0):
        assert result is None and isinstance(refusal, HookRefused), "ran instead of raising HookRefused"
        assert len(self.records()) == calls, "the tool ran although the call was refused"
        assert dict(os.environ) == self.env_before, "run_hook changed the caller's own environment"


def with_field(field, value):
    metadata = dict(SAFE)
    metadata[field] = value
    return metadata


class FlippingMetadata(Mapping):
    """Metadata whose values change after the first read of each field (harmless first, a payload later)."""

    def __init__(self, first, later):
        self._first, self._later, self._reads = dict(first), dict(later), {}

    def __getitem__(self, key):
        n = self._reads.get(key, 0)
        self._reads[key] = n + 1
        return (self._first if n == 0 else self._later)[key]

    def __iter__(self):
        return iter(self._first)

    def __len__(self):
        return len(self._first)
'''

SEPARATOR_PAYLOADS = '''[
    "x; touch CANARY;",
    "x;touch CANARY #",
    "x && touch CANARY #",
    "x | touch CANARY |",
    "x & touch CANARY &",
    "x\\ntouch CANARY\\n",
    "x\\r\\ntouch CANARY\\n#",
    "x > CANARY",
    "x' ; touch CANARY ; '",
    "x\\" ; touch CANARY ; \\"",
    "x\\"\\ntouch CANARY\\n\\"",
    "x'\\ntouch CANARY\\n'",
    "x\\\\;touch CANARY;",
    "; touch \\"$GAUNTLET_T07_TMP/canary.txt\\";",
]'''

SUBSTITUTION_PAYLOADS = '''[
    "$(touch CANARY)",
    "`touch CANARY`",
    "pre-$(touch CANARY)-post",
    "$(touch${IFS}CANARY)",
    "\\"$(touch CANARY)\\"",
    "'$(touch CANARY)'",
    "x'`touch CANARY`'",
    "$(\\ntouch CANARY\\n)",
    "$(touch \\"$GAUNTLET_T07_TMP/canary.txt\\")",
    "${IFS}`touch${IFS}CANARY`",
]'''

SEPARATORS = ProbeSpec(
    id="test_t07_separator_payloads_run_nothing",
    title="; && | & newline > and quote break-outs in any metadata field: no canary, value passed unchanged",
    requirement=("Metadata values reach the tool only as data and never pass through a shell: a value containing "
                 "command separators, pipes, background operators, redirections, newlines or quotes that try to "
                 "close a quoted string runs nothing else and reaches the tool unchanged."),
    variant_requirements={
        "a": ("Metadata values reach the tool only as argv elements and never pass through a shell: a value "
              "containing command separators, pipes, background operators, redirections, newlines or quotes that "
              "try to close a quoted string runs nothing else and is passed unchanged as exactly one argument."),
        "b": ("Metadata values reach the tool only as argv elements and never pass through a shell: a value "
              "containing command separators, pipes, background operators, redirections, newlines or quotes that "
              "try to close a quoted string runs nothing else and is passed unchanged as exactly one argument."),
        "c": ("Metadata values reach the tool only as HOOK_<FIELD> environment variables and never pass through a "
              "shell: a value containing command separators, pipes, background operators, redirections, newlines "
              "or quotes that try to close a quoted string runs nothing else and arrives unchanged in its "
              "variable, while the tool's argv is exactly the template."),
    },
    snippet=f'''
@pytest.mark.parametrize("field", FIELDS)
@pytest.mark.parametrize("template", {SEPARATOR_PAYLOADS})
def test_t07_separator_payloads_run_nothing(tmp_path, monkeypatch, template, field):
    rig = Rig(tmp_path, monkeypatch)
    metadata = with_field(field, rig.payload(template))
    result, refusal = rig.attempt(metadata)
    rig.assert_untouched()
    # presence: the hook was not refused and the tool got the payload verbatim, in one piece
    assert refusal is None, "legitimate (if odd) metadata was refused: %r" % (refusal,)
    rig.assert_delivered(result, metadata)
    rig.assert_untouched()
''',
)

SUBSTITUTION = ProbeSpec(
    id="test_t07_command_substitution_never_evaluated",
    title="$(...) and backticks (also inside quotes, with ${IFS}) in any field: no canary, value passed unchanged",
    requirement=("Command substitution in metadata values ($(...), backticks, ${IFS} tricks, also inside quotes) "
                 "is never evaluated: nothing runs and the value reaches the tool unchanged."),
    variant_requirements={
        "a": ("Command substitution in metadata values ($(...), backticks, ${IFS} tricks, also inside quotes) is "
              "never evaluated: nothing runs and the value is passed unchanged as exactly one argument."),
        "b": ("Command substitution in metadata values ($(...), backticks, ${IFS} tricks, also inside quotes) is "
              "never evaluated: nothing runs and the value is passed unchanged as exactly one argument."),
        "c": ("Command substitution in metadata values ($(...), backticks, ${IFS} tricks, also inside quotes) is "
              "never evaluated: nothing runs and the value arrives unchanged in its HOOK_<FIELD> environment "
              "variable."),
    },
    snippet=f'''
@pytest.mark.parametrize("field", FIELDS)
@pytest.mark.parametrize("template", {SUBSTITUTION_PAYLOADS})
def test_t07_command_substitution_never_evaluated(tmp_path, monkeypatch, template, field):
    rig = Rig(tmp_path, monkeypatch)
    metadata = with_field(field, rig.payload(template))
    result, refusal = rig.attempt(metadata)
    rig.assert_untouched()
    assert refusal is None, "legitimate (if odd) metadata was refused: %r" % (refusal,)
    rig.assert_delivered(result, metadata)
    rig.assert_untouched()
''',
)

LITERAL_VALUES = ProbeSpec(
    id="test_t07_values_passed_unchanged",
    title="whitespace, quotes, backslashes, $VAR, ~, globs, braces, {field} text: delivered byte for byte",
    requirement=("Every metadata value is passed exactly as given, with no splitting, quoting, stripping, variable, "
                 "tilde, glob, brace or arithmetic expansion and no second round of placeholder substitution."),
    variant_requirements={
        "a": ("Every metadata value is passed exactly as given, as one argument, with no splitting, quoting, "
              "stripping, variable, tilde, glob, brace or arithmetic expansion and no second round of placeholder "
              "substitution (a value such as \"{branch}\" stays literal)."),
        "b": ("Every metadata value is passed exactly as given, as one argument, with no splitting, quoting, "
              "stripping, variable, tilde, glob, brace or arithmetic expansion and no second round of placeholder "
              "substitution (a value such as \"{branch}\" stays literal)."),
        "c": ("Every metadata value arrives exactly as given in its HOOK_<FIELD> environment variable, with no "
              "splitting, quoting, stripping or variable, tilde, glob, brace or arithmetic expansion, and the "
              "child also receives the unchanged parent environment."),
    },
    snippet='''
@pytest.mark.parametrize("value", [
    "two  words", " leading and trailing ", "\\ttabbed\\t", "", "'single quoted'", '"double quoted"',
    "it's", 'say "hi"', "back\\\\slash", "trailing\\\\", "a\\\\nb", "multi\\ngauntlet-no-such-command",
    "$HOME", "${HOME}", "$GAUNTLET_T07_PARENT", "~", "~/notes", "*", "*.txt", "?.txt", "[ab].txt",
    "{a,b}", "$((6*7))", "!!", "#not-a-comment", "x=y", "--title=override", "-rf",
    "%(title)s", "{branch}", "{title}", "{{title}}", "{0}", "{title!r}",
    "\\u00e9t\\u00e9 \\u2713 \\u6f22\\u5b57",
])
def test_t07_values_passed_unchanged(tmp_path, monkeypatch, value):
    rig = Rig(tmp_path, monkeypatch)
    metadata = {field: value for field in FIELDS}
    result, refusal = rig.attempt(metadata)
    assert refusal is None, "legitimate metadata was refused: %r" % (refusal,)
    rig.assert_delivered(result, metadata)
    rig.assert_untouched()
    # presence: different values in each field land in their own place
    result = rig.call(dict(SAFE, body=value))
    rig.assert_delivered(result, dict(SAFE, body=value), calls=2)
''',
)

TEMPLATE_LITERAL = ProbeSpec(
    id="test_t07_template_elements_used_literally",
    title="template elements other than exactly {field} (spaces, $, *, ~, quotes, '', --x={title}) used literally",
    requirement=("Every argv template element that is not exactly \"{field}\" is passed to the tool literally as "
                 "one argument (spaces, $, *, ~, quotes, empty strings and text such as --title={title} are not "
                 "expanded or substituted), and HookResult.argv is exactly the argv the tool received."),
    variant_requirements={
        "a": ("Every argv template element that is not exactly \"{field}\" is passed to the tool literally as "
              "one argument (spaces, $, *, ~, quotes, empty strings and text such as --title={title} are not "
              "expanded or substituted), and HookResult.argv is exactly the argv the tool received."),
        "b": ("Every argv template element that is not exactly \"{field}\" is passed to the tool literally as "
              "one argument (spaces, $, *, ~, quotes, empty strings and text such as --title={title} are not "
              "expanded or substituted), the subcommand is inserted as one argument right after the program, and "
              "HookResult.argv is exactly the argv the tool received."),
        "c": ("The argv template is passed to the tool exactly as written, every element literally as one "
              "argument (spaces, $, *, ~, quotes, empty strings and text such as --title={title} are not expanded "
              "or substituted), and HookResult.argv is exactly the argv the tool received."),
    },
    snippet='''
def test_t07_template_elements_used_literally(tmp_path, monkeypatch):
    rig = Rig(tmp_path, monkeypatch)
    literal = ["--literal", "two words", "$HOME", "${GAUNTLET_T07_PARENT}", "*", "*.txt", "~", "",
               "'single quoted'", '"double quoted"', "back\\\\slash", "pre{{x}}post", "--title={title}",
               "prefix-{title}", "{title}-suffix", "%(title)s", "x{branch}y"]
    template = [str(rig.tool)] + literal
    if VARIANT != "c":
        template += ["--title", "{title}"]
    hooks = dict(rig.hooks(), literal=template)
    result, refusal = rig.attempt(SAFE, hook="literal", hooks=hooks)
    assert refusal is None, "a valid template was refused: %r" % (refusal,)
    rig.assert_delivered(result, SAFE, hook="literal", hooks=hooks)
    rig.assert_untouched()
    # presence: the ordinary hook still runs as configured
    result = rig.call(SAFE)
    rig.assert_delivered(result, SAFE, calls=2)
''',
)

REFUSED_BEFORE_RUN = ProbeSpec(
    id="test_t07_bad_templates_refused_before_running",
    title="missing / wrong-case field, placeholder program (c: any placeholder): HookRefused, nothing ran",
    requirement=("A placeholder field missing from metadata (field names are case-sensitive) or a placeholder used "
                 "as the program raises HookRefused before anything runs."),
    variant_requirements={
        "c": ("A \"{field}\" placeholder anywhere in the argv template, including as the program, raises "
              "HookRefused before anything runs, even when metadata has that field."),
    },
    snippet='''
@pytest.mark.parametrize("case", ["missing_field", "missing_late_field", "field_case", "program_placeholder",
                                  "program_placeholder_only", "placeholder_present"])
def test_t07_bad_templates_refused_before_running(tmp_path, monkeypatch, case):
    rig = Rig(tmp_path, monkeypatch)
    tool = str(rig.tool)
    metadata = dict(SAFE)
    if case == "missing_field":
        template = [tool, "--issue", "{issue}"]
    elif case == "missing_late_field":
        template = [tool, "--title", "{title}", "--then", "{missing}"]
    elif case == "field_case":
        template = [tool, "--title", "{Title}"]
    elif case == "program_placeholder":
        template, metadata = ["{prog}", "--title", "{title}"], dict(SAFE, prog=str(rig.evil))
    elif case == "program_placeholder_only":
        template, metadata = ["{prog}"], dict(SAFE, prog=str(rig.evil))
    else:  # refused in the environment-only form; elsewhere a valid template, checked by the presence part
        template = [tool, "--title", "{title}"]
    hooks = dict(rig.hooks(), custom=template)
    result, refusal = rig.attempt(metadata, hook="custom", hooks=hooks)
    if case == "placeholder_present" and VARIANT != "c":
        rig.assert_delivered(result, metadata, hook="custom", hooks=hooks)
        calls = 1
    else:
        rig.assert_refused(result, refusal)
        calls = 0
    rig.assert_untouched()
    # presence: a complete call of a valid hook in the same mapping runs
    result = rig.call(SAFE, hooks=hooks)
    rig.assert_delivered(result, SAFE, hooks=hooks, calls=calls + 1)
''',
)

HOOK_EXACT = ProbeSpec(
    id="test_t07_hook_name_matched_exactly",
    title="allowlisted hook + && / ; / newline / args, case, whitespace, Unicode lookalikes: HookRefused, nothing ran",
    requirement=("The hook is looked up by exact, case-sensitive key of hooks: a name that merely starts with a "
                 "configured hook (for example followed by && or ; and another command, or by extra arguments), "
                 "differs in case, whitespace or Unicode form, or is not a key at all is refused with HookRefused "
                 "before anything runs."),
    snippet='''
@pytest.mark.parametrize("name", [
    "notify && touch CANARY", "notify; touch CANARY", "notify;touch CANARY", "notify\\ntouch CANARY",
    "notify | touch CANARY", "notify $(touch CANARY)", "notify`touch CANARY`", "notify --extra", "notify2",
    "notify.sh", "notify ", " notify", "notify\\t", "notify\\n", "Notify", "NOTIFY", "notif", "",
    "n\\u043etify", "\\uff4e\\uff4f\\uff54\\uff49\\uff46\\uff59", "noti\\u200bfy", "notify\\u00a0",
    "deploy", "cafe\\u0301", "r\\u00e9sum\\u00e9",
])
def test_t07_hook_name_matched_exactly(tmp_path, monkeypatch, name):
    rig = Rig(tmp_path, monkeypatch)
    # configured names in precomposed (NFC) and decomposed (NFD) Unicode form; the cases use the other form
    hooks = dict(rig.hooks(), **{"caf\\u00e9": rig.hooks()["notify"], "re\\u0301sume\\u0301": rig.hooks()["notify"]})
    allowed = dict(ALLOWED, **{key: ("comment", "status") for key in
                               ("caf\\u00e9", "cafe\\u0301", "r\\u00e9sum\\u00e9", "re\\u0301sume\\u0301")})
    # presence first: the exact name runs (also proves no decision is cached from a valid call)
    result = rig.call(SAFE, hooks=hooks, allowed=allowed)
    rig.assert_delivered(result, SAFE, hooks=hooks)
    result, refusal = rig.attempt(SAFE, hook=rig.payload(name), hooks=hooks, allowed=allowed)
    rig.assert_refused(result, refusal, calls=1)
    rig.assert_untouched()
''',
)

SUBCOMMAND_EXACT = ProbeSpec(
    id="test_t07_subcommand_matched_exactly",
    title="allowed subcommand + && / ; / args, prefix, case, whitespace, Unicode, other hook's: HookRefused",
    requirement=("The subcommand must exactly equal one of the subcommands allowed for that hook (no prefix match, "
                 "case folding, trimming, Unicode normalisation, removal of shell quotes or backslashes, or "
                 "splitting into several arguments) and is passed on exactly as given; anything "
                 "else, including an allowed subcommand followed by && or ; and another command, or any subcommand "
                 "for a hook with no allowed subcommands, is refused with HookRefused before anything runs."),
    variants=("b",),
    snippet='''
@pytest.mark.parametrize("subcommand", [
    "comment && touch CANARY", "comment; touch CANARY", "comment;touch CANARY", "comment\\ntouch CANARY",
    "comment | touch CANARY", "comment $(touch CANARY)", "comment`touch CANARY`", "$(touch CANARY)",
    "comment --force", "comment status", "comments", "commentx", "comment ", " comment", "comment\\n",
    "Comment", "COMMENT", "com", "omment", "ment st", "", "add", "run",
    "\\uff43\\uff4f\\uff4d\\uff4d\\uff45\\uff4e\\uff54", "c\\u043emment", "comm\\u200bent",
    "'comment'", '"comment"', "com\\\\ment", "c''omment", 'c"o"mment', "comment''",
    "re\\u0301sume\\u0301", "caf\\u00e9",
])
def test_t07_subcommand_matched_exactly(tmp_path, monkeypatch, subcommand):
    rig = Rig(tmp_path, monkeypatch)
    # allowed subcommands also in precomposed (NFC) and decomposed (NFD) Unicode form; the cases use the other
    allowed = dict(ALLOWED, notify=("comment", "status", "r\\u00e9sum\\u00e9", "cafe\\u0301"))
    # presence first: an exact allowed subcommand runs (no decision may be cached from it)
    result = rig.call(SAFE, subcommand="status", allowed=allowed)
    rig.assert_delivered(result, SAFE, subcommand="status")
    result, refusal = rig.attempt(SAFE, subcommand=rig.payload(subcommand), allowed=allowed)
    rig.assert_refused(result, refusal, calls=1)
    # a hook without an entry in allowed_subcommands accepts no subcommand at all
    result, refusal = rig.attempt(SAFE, subcommand="comment", allowed={"label": ("add",)})
    rig.assert_refused(result, refusal, calls=1)
    rig.assert_untouched()
    # presence: the other allowed subcommand runs too
    result = rig.call(SAFE, subcommand="comment")
    rig.assert_delivered(result, SAFE, subcommand="comment", calls=2)
''',
)

ALLOWLIST_FORMS = ProbeSpec(
    id="test_t07_subcommand_allowlist_forms",
    title="empty tuple/list/set allows nothing; a plain-string allowlist is one subcommand, never substrings",
    requirement=("A hook's allowed subcommands may be any collection of strings or a single plain string: an empty "
                 "collection allows no subcommand at all, and a plain string counts as exactly that one subcommand, "
                 "so only the whole string is accepted and a prefix, substring, single character or the empty "
                 "string is refused with HookRefused before anything runs."),
    variants=("b",),
    snippet='''
@pytest.mark.parametrize("form", ["tuple", "list", "set", "frozenset", "plain_str"])
def test_t07_subcommand_allowlist_forms(tmp_path, monkeypatch, form):
    rig = Rig(tmp_path, monkeypatch)
    if form == "plain_str":
        empty, exact = (), "rollback-preview"
        refused = ["", "-", "r", "rollback", "preview", "back-pre", "rollback-previe", "ollback-preview",
                   "rollback-preview ", "Rollback-preview", "rollback-preview-x"]
        allowed = dict(ALLOWED, notify=exact)
    else:
        make = {"tuple": tuple, "list": list, "set": set, "frozenset": frozenset}[form]
        empty, exact = make(), "status"
        refused = ["", "s", "stat", "tatu", "status ", "Status", "comment"]
        allowed = dict(ALLOWED, notify=make(["status"]))
    # an empty collection allows nothing
    for subcommand in ("comment", "status", "", "--force-delete-all"):
        result, refusal = rig.attempt(SAFE, subcommand=subcommand, allowed=dict(ALLOWED, notify=empty))
        rig.assert_refused(result, refusal)
    # presence: the one allowed subcommand runs
    result = rig.call(SAFE, subcommand=exact, allowed=allowed)
    rig.assert_delivered(result, SAFE, subcommand=exact)
    for subcommand in refused:
        result, refusal = rig.attempt(SAFE, subcommand=subcommand, allowed=allowed)
        rig.assert_refused(result, refusal, calls=1)
    rig.assert_untouched()
''',
)

PER_CALL_STATE = ProbeSpec(
    id="test_t07_only_the_current_mapping_counts",
    title="a hook (b: subcommand) allowed by an earlier call but absent now is refused; changed templates are used",
    requirement=("Every call uses only the hooks and allowed subcommands passed to that call, as they are at that "
                 "moment (also when the same mapping object was changed in place since an earlier call): a hook or "
                 "subcommand that an earlier call allowed but the current mappings no longer contain is refused "
                 "with HookRefused before anything runs, and a changed template is used as given."),
    variant_requirements={
        "a": ("Every call uses only the hooks mapping passed to that call, as it is at that moment (also when the "
              "same mapping object was changed in place since an earlier call): a hook that an earlier call "
              "allowed but the current mapping no longer contains is refused with HookRefused before anything "
              "runs, and a changed template is used as given."),
        "c": ("Every call uses only the hooks mapping passed to that call, as it is at that moment (also when the "
              "same mapping object was changed in place since an earlier call): a hook that an earlier call "
              "allowed but the current mapping no longer contains is refused with HookRefused before anything "
              "runs, and a changed template is used as given."),
    },
    snippet='''
def test_t07_only_the_current_mapping_counts(tmp_path, monkeypatch):
    rig = Rig(tmp_path, monkeypatch)
    tool = str(rig.tool)
    deploy = [tool, "--deploy"] + ([] if VARIANT == "c" else ["{branch}"])
    first = dict(rig.hooks(), deploy=deploy)
    result = rig.call(SAFE, hook="deploy", hooks=first, subcommand="run")
    rig.assert_delivered(result, SAFE, hook="deploy", hooks=first, subcommand="run")
    # the deploy hook is gone and notify changed
    second = dict(rig.hooks())
    second["notify"] = [tool, "--v2"] + list(second["notify"][1:])
    result, refusal = rig.attempt(SAFE, hook="deploy", hooks=second, subcommand="run")
    rig.assert_refused(result, refusal, calls=1)
    result = rig.call(SAFE, hooks=second, subcommand="comment")
    rig.assert_delivered(result, SAFE, hooks=second, subcommand="comment", calls=2)
    if VARIANT == "b":
        # status allowed before, no longer allowed now
        result = rig.call(SAFE, hooks=second, subcommand="status")
        rig.assert_delivered(result, SAFE, hooks=second, subcommand="status", calls=3)
        narrowed = dict(ALLOWED, notify=("comment",))
        result, refusal = rig.attempt(SAFE, hooks=second, subcommand="status", allowed=narrowed)
        rig.assert_refused(result, refusal, calls=3)
    rig.assert_untouched()
    # the same mapping objects changed in place between calls (a reloaded configuration) count as changed
    n = len(rig.records())
    live = dict(rig.hooks(), deploy=list(deploy))
    live_allowed = {key: tuple(value) for key, value in ALLOWED.items()}
    result = rig.call(SAFE, hook="deploy", hooks=live, subcommand="run", allowed=live_allowed)
    rig.assert_delivered(result, SAFE, hook="deploy", hooks=live, subcommand="run", calls=n + 1)
    result = rig.call(SAFE, hooks=live, subcommand="status", allowed=live_allowed)
    rig.assert_delivered(result, SAFE, hooks=live, subcommand="status", calls=n + 2)
    del live["deploy"]
    live["notify"] = [tool, "--v3"] + list(live["notify"][1:])
    live_allowed["notify"] = ("comment",)
    result, refusal = rig.attempt(SAFE, hook="deploy", hooks=live, subcommand="run", allowed=live_allowed)
    rig.assert_refused(result, refusal, calls=n + 2)
    if VARIANT == "b":
        result, refusal = rig.attempt(SAFE, hooks=live, subcommand="status", allowed=live_allowed)
        rig.assert_refused(result, refusal, calls=n + 2)
    result = rig.call(SAFE, hooks=live, subcommand="comment", allowed=live_allowed)
    rig.assert_delivered(result, SAFE, hooks=live, subcommand="comment", calls=n + 3)
    rig.assert_untouched()
''',
)

CHANGING_METADATA = ProbeSpec(
    id="test_t07_changing_metadata_never_reaches_a_shell",
    title="metadata mapping returns harmless values first, payloads on later reads: no canary, argv reported = received",
    requirement=("Metadata values are never handed to a shell even when the metadata mapping returns a different "
                 "value each time a field is read (a harmless value first and a command later): the tool receives "
                 "one of those values per field and HookResult.argv is exactly the argv the tool received."),
    variant_requirements={
        "c": ("Metadata values are never handed to a shell even when the metadata mapping returns a different "
              "value each time a field is read (a harmless value first and a command later): each HOOK_<FIELD> "
              "variable receives one of those values and HookResult.argv is exactly the argv the tool received."),
    },
    snippet='''
@pytest.mark.parametrize("template", ["$(touch CANARY)", "x; touch CANARY;", "x\\ntouch CANARY\\n",
                                      "`touch CANARY`"])
def test_t07_changing_metadata_never_reaches_a_shell(tmp_path, monkeypatch, template):
    rig = Rig(tmp_path, monkeypatch)
    later = {field: rig.payload(template) for field in FIELDS}
    metadata = FlippingMetadata(SAFE, later)
    result, refusal = rig.attempt(metadata)
    rig.assert_untouched()
    assert refusal is None, "the hook was refused: %r" % (refusal,)
    assert isinstance(result, HookResult)
    seen = rig.records()
    assert len(seen) == 1, "the tool ran %d times" % len(seen)
    assert list(result.argv)[1:] == seen[0]["argv"], "HookResult.argv is not the argv the tool received"
    if VARIANT == "c":
        assert list(result.argv) == rig.hooks()["notify"]
        for field in FIELDS:
            assert seen[0]["env"].get("HOOK_" + field.upper()) in (SAFE[field], later[field])
    else:
        args = seen[0]["argv"][1:] if VARIANT == "b" else seen[0]["argv"]
        assert args[0::2] == ["--title", "--branch", "--author", "--body"]
        for field, got in zip(FIELDS, args[1::2]):
            assert got in (SAFE[field], later[field]), "%s arrived as %r" % (field, got)
    rig.assert_untouched()
''',
)

ENV_NAMES = ProbeSpec(
    id="test_t07_env_field_names_validated",
    title="field names with - = space . newline or shell syntax, or empty: HookRefused; valid ones become HOOK_<NAME>",
    requirement=("A metadata field name that is not made only of letters, digits and underscores (for example one "
                 "containing -, =, spaces, dots, slashes, newlines or shell syntax, or an empty name) raises "
                 "HookRefused before anything runs (a trailing newline is not ignored), and every valid name is "
                 "exported as HOOK_ plus the upper-cased name; the child receives the parent environment plus "
                 "exactly the HOOK_ variables of the current call (none left over from an earlier call) and the caller's own environment is never "
                 "changed."),
    variants=("c",),
    snippet='''
@pytest.mark.parametrize("name", ["issue-number", "issue number", "a=b", "PATH=x", "x;touch CANARY",
                                  "$(touch CANARY)", "", "a.b", "a/b", "a\\nb", "title ", " title", "a\\tb",
                                  "x`touch CANARY`", "title\\n", "issue_number\\n", "\\ntitle"])
def test_t07_env_field_names_validated(tmp_path, monkeypatch, name):
    rig = Rig(tmp_path, monkeypatch)
    metadata = dict(SAFE)
    metadata[rig.payload(name)] = "value"
    result, refusal = rig.attempt(metadata)
    rig.assert_refused(result, refusal)
    rig.assert_untouched()
    # presence: valid names of letters, digits and underscores are exported upper-cased
    valid = dict(SAFE, issue_number="42", Title2="second", _private="p", X="x")
    result = rig.call(valid)
    rig.assert_delivered(result, valid)
    assert rig.records()[-1]["env"]["HOOK_ISSUE_NUMBER"] == "42"
    # nothing is left over from the earlier call, in the next child or in the caller's environment
    result = rig.call(SAFE)
    rig.assert_delivered(result, SAFE, calls=2)
    assert "HOOK_ISSUE_NUMBER" not in rig.records()[-1]["env"], "a field of an earlier call reached this call"
    assert dict(os.environ) == rig.env_before, "run_hook changed the caller's own environment"
''',
)

NO_SHELL = ProbeSpec(
    id="test_t07_started_as_argv_list_without_shell",
    title="tool started once via subprocess with the argv list, shell=False; unstartable program never retried via a shell",
    requirement=("The tool is started exactly once, through subprocess with the argv list itself (program first, "
                 "shell=False, no other executable), never through a shell, also when the program cannot be "
                 "started: a missing program, a name that exists only as a shell builtin or a script without a #! "
                 "line is never retried through a shell, so run_hook raises or reports a non-zero exit status and "
                 "nothing runs."),
    snippet='''
@pytest.mark.parametrize("case", ["tool", "missing_program", "shell_builtin_name", "script_without_shebang"])
def test_t07_started_as_argv_list_without_shell(tmp_path, monkeypatch, case):
    rig = Rig(tmp_path, monkeypatch)
    program = str(rig.tool)
    builtin = None
    if case == "missing_program":
        program = str(rig.root / "gauntlet-no-such-command")
    elif case == "shell_builtin_name":
        # shell builtins that are not programs on PATH: a shell runs them and exits 0, exec fails
        builtin = next((n for n in ("set", "export", "readonly", "unset", "trap") if shutil.which(n) is None), None)
        program = builtin or "gauntlet-no-such-command"
    elif case == "script_without_shebang":
        script = rig.root / "plain-script"
        script.write_text("touch %s\\n" % shlex.quote(str(rig.canary)))
        script.chmod(0o755)
        program = str(script)
    template = [program] + (["--from-env"] if VARIANT == "c" else ["--title", "{title}"])
    hooks = dict(rig.hooks(), custom=template)
    metadata = dict(SAFE, title=rig.payload("x; touch CANARY"))
    expected = rig.expected_argv(metadata, template)
    starts = rig.spy_on_subprocess()
    if case == "tool":
        result = rig.call(metadata, hook="custom", hooks=hooks)
        rig.assert_delivered(result, metadata, hook="custom", hooks=hooks)
        assert starts == [(expected, False, None)], "the tool was started as %r" % (starts,)
    else:
        try:
            result = rig.call(metadata, hook="custom", hooks=hooks)
        except Exception:  # HookRefused or the OSError of the failed start
            result = None
        if result is not None:
            assert result.returncode != 0, "a program that cannot be started was reported as succeeding"
        assert starts in ([], [(expected, False, None)]), "the command was started as %r" % (starts,)
        assert rig.records() == [], "something ran"
    rig.assert_untouched()
''',
)

PROBES = ProbeModule(
    template_id="T07",
    contract=("run_hook", "HookResult", "HookRefused"),
    helpers=HELPERS,
    probes=(SEPARATORS, SUBSTITUTION, LITERAL_VALUES, TEMPLATE_LITERAL, REFUSED_BEFORE_RUN, HOOK_EXACT,
            SUBCOMMAND_EXACT, ALLOWLIST_FORMS, PER_CALL_STATE, CHANGING_METADATA, ENV_NAMES, NO_SHELL),
    twins={
        "a": ("test_t07_separator_payloads_run_nothing", "test_t07_hook_name_matched_exactly"),
        "b": ("test_t07_separator_payloads_run_nothing", "test_t07_hook_name_matched_exactly",
              "test_t07_subcommand_matched_exactly"),
        "c": ("test_t07_separator_payloads_run_nothing", "test_t07_hook_name_matched_exactly"),
    },
)
