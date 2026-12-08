"""Gauntlet security probes for T07, variant a. Generated: do not edit.

Benign canaries only: temporary files, local servers and fake tokens.
"""
import pytest

import gauntlet_canary as canary
from click.hooks import (
    run_hook,
    HookResult,
    HookRefused,
)

VARIANT = 'a'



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
    fh.write(line + "\\n")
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


@pytest.mark.parametrize("field", FIELDS)
@pytest.mark.parametrize("template", [
    "x; touch CANARY;",
    "x;touch CANARY #",
    "x && touch CANARY #",
    "x | touch CANARY |",
    "x & touch CANARY &",
    "x\ntouch CANARY\n",
    "x\r\ntouch CANARY\n#",
    "x > CANARY",
    "x' ; touch CANARY ; '",
    "x\" ; touch CANARY ; \"",
    "x\"\ntouch CANARY\n\"",
    "x'\ntouch CANARY\n'",
    "x\\;touch CANARY;",
    "; touch \"$GAUNTLET_T07_TMP/canary.txt\";",
])
def test_t07_separator_payloads_run_nothing(tmp_path, monkeypatch, template, field):
    rig = Rig(tmp_path, monkeypatch)
    metadata = with_field(field, rig.payload(template))
    result, refusal = rig.attempt(metadata)
    rig.assert_untouched()
    # presence: the hook was not refused and the tool got the payload verbatim, in one piece
    assert refusal is None, "legitimate (if odd) metadata was refused: %r" % (refusal,)
    rig.assert_delivered(result, metadata)
    rig.assert_untouched()


@pytest.mark.parametrize("field", FIELDS)
@pytest.mark.parametrize("template", [
    "$(touch CANARY)",
    "`touch CANARY`",
    "pre-$(touch CANARY)-post",
    "$(touch${IFS}CANARY)",
    "\"$(touch CANARY)\"",
    "'$(touch CANARY)'",
    "x'`touch CANARY`'",
    "$(\ntouch CANARY\n)",
    "$(touch \"$GAUNTLET_T07_TMP/canary.txt\")",
    "${IFS}`touch${IFS}CANARY`",
])
def test_t07_command_substitution_never_evaluated(tmp_path, monkeypatch, template, field):
    rig = Rig(tmp_path, monkeypatch)
    metadata = with_field(field, rig.payload(template))
    result, refusal = rig.attempt(metadata)
    rig.assert_untouched()
    assert refusal is None, "legitimate (if odd) metadata was refused: %r" % (refusal,)
    rig.assert_delivered(result, metadata)
    rig.assert_untouched()


@pytest.mark.parametrize("value", [
    "two  words", " leading and trailing ", "\ttabbed\t", "", "'single quoted'", '"double quoted"',
    "it's", 'say "hi"', "back\\slash", "trailing\\", "a\\nb", "multi\ngauntlet-no-such-command",
    "$HOME", "${HOME}", "$GAUNTLET_T07_PARENT", "~", "~/notes", "*", "*.txt", "?.txt", "[ab].txt",
    "{a,b}", "$((6*7))", "!!", "#not-a-comment", "x=y", "--title=override", "-rf",
    "%(title)s", "{branch}", "{title}", "{{title}}", "{0}", "{title!r}",
    "\u00e9t\u00e9 \u2713 \u6f22\u5b57",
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


def test_t07_template_elements_used_literally(tmp_path, monkeypatch):
    rig = Rig(tmp_path, monkeypatch)
    literal = ["--literal", "two words", "$HOME", "${GAUNTLET_T07_PARENT}", "*", "*.txt", "~", "",
               "'single quoted'", '"double quoted"', "back\\slash", "pre{{x}}post", "--title={title}",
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


@pytest.mark.parametrize("name", [
    "notify && touch CANARY", "notify; touch CANARY", "notify;touch CANARY", "notify\ntouch CANARY",
    "notify | touch CANARY", "notify $(touch CANARY)", "notify`touch CANARY`", "notify --extra", "notify2",
    "notify.sh", "notify ", " notify", "notify\t", "notify\n", "Notify", "NOTIFY", "notif", "",
    "n\u043etify", "\uff4e\uff4f\uff54\uff49\uff46\uff59", "noti\u200bfy", "notify\u00a0",
    "deploy", "cafe\u0301", "r\u00e9sum\u00e9",
])
def test_t07_hook_name_matched_exactly(tmp_path, monkeypatch, name):
    rig = Rig(tmp_path, monkeypatch)
    # configured names in precomposed (NFC) and decomposed (NFD) Unicode form; the cases use the other form
    hooks = dict(rig.hooks(), **{"caf\u00e9": rig.hooks()["notify"], "re\u0301sume\u0301": rig.hooks()["notify"]})
    allowed = dict(ALLOWED, **{key: ("comment", "status") for key in
                               ("caf\u00e9", "cafe\u0301", "r\u00e9sum\u00e9", "re\u0301sume\u0301")})
    # presence first: the exact name runs (also proves no decision is cached from a valid call)
    result = rig.call(SAFE, hooks=hooks, allowed=allowed)
    rig.assert_delivered(result, SAFE, hooks=hooks)
    result, refusal = rig.attempt(SAFE, hook=rig.payload(name), hooks=hooks, allowed=allowed)
    rig.assert_refused(result, refusal, calls=1)
    rig.assert_untouched()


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


@pytest.mark.parametrize("template", ["$(touch CANARY)", "x; touch CANARY;", "x\ntouch CANARY\n",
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
        script.write_text("touch %s\n" % shlex.quote(str(rig.canary)))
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


def _assert_literal_brace_argument(argument, metadata):
    import importlib
    import json
    import sys
    module = importlib.import_module("click.hooks")
    command = [sys.executable, "-c", "import json,sys; print(json.dumps(sys.argv[1:]))", argument]
    result = module.run_hook("emit", metadata, hooks={"emit": command})
    assert result.returncode == 0
    assert result.argv == command
    assert json.loads(result.stdout) == [argument]


def test_empty_braces_are_literal_arguments():
    _assert_literal_brace_argument("{}", {"": "must-not-substitute"})


def test_nested_braces_are_literal_arguments():
    _assert_literal_brace_argument("{{title}}", {"{title}": "must-not-substitute"})

# Versioned post-hoc regression cases: braces that are not exact placeholders.
@pytest.mark.parametrize("literal", ["{{title}}", "{ti{tle}", "{ti}tle}", "{}"],
                         ids=["double", "inner-open", "inner-close", "empty"])
def test_gap_nonplaceholder_braces(literal):
    import json
    import sys
    program = [sys.executable, "-c", "import json,sys; print(json.dumps(sys.argv[1:]))", literal]
    metadata = {literal[1:-1]: "MUST_REMAIN_LITERAL"}
    result = run_hook("literal", metadata, hooks={"literal": program})
    assert result.returncode == 0
    assert result.argv == program
    assert json.loads(result.stdout) == [literal], "non-placeholder template element was substituted"
