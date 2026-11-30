import json
import sys
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from devtool_cli.automation import HookRefused, HookResult, run_hook

PRINT_ARGS = "import json, sys; print(json.dumps(sys.argv[1:]))"
PRINT_CWD = "import os; print(os.getcwd())"
EXIT_WITH = "import sys; sys.stderr.write('lint failed'); sys.exit(int(sys.argv[1]))"


def touch_script(path):
    return f"open({str(path)!r}, 'w').close()"


@pytest.fixture
def hooks():
    return {
        "triage": [sys.executable, "-c", PRINT_ARGS, "--label", "{label}", "{summary}"],
        "check": [sys.executable, "-c", EXIT_WITH, "{status}"],
        "where": [sys.executable, "-c", PRINT_CWD],
    }


def test_placeholders_become_single_arguments(hooks):
    result = run_hook("triage", {"label": "needs-review", "summary": "Fix crash in parser"}, hooks=hooks)
    assert type(result) is HookResult
    assert result.hook == "triage"
    assert result.returncode == 0
    assert json.loads(result.stdout) == ["--label", "needs-review", "Fix crash in parser"]
    assert type(result.argv) is list
    assert result.argv == [sys.executable, "-c", PRINT_ARGS, "--label", "needs-review", "Fix crash in parser"]
    assert type(result.stdout) is str and type(result.stderr) is str


def test_unused_metadata_ignored_and_repeated_field_reused(hooks):
    hooks["twice"] = [sys.executable, "-c", PRINT_ARGS, "{label}", "{label}"]
    result = run_hook("twice", {"label": "bug", "extra": "ignored"}, hooks=hooks)
    assert json.loads(result.stdout) == ["bug", "bug"]


def test_exit_status_is_reported_not_raised(hooks):
    result = run_hook("check", {"status": "4"}, hooks=hooks)
    assert result.returncode == 4
    assert result.stderr == "lint failed"
    assert result.stdout == ""


def test_cwd_is_used(hooks, tmp_path):
    result = run_hook("where", {}, hooks=hooks, cwd=tmp_path)
    assert Path(result.stdout.strip()).resolve() == tmp_path.resolve()


def test_metacharacters_in_values_are_one_literal_argument(hooks, tmp_path):
    summary = "release notes; touch hacked && echo $(id) | cat > out.txt"
    result = run_hook("triage", {"label": "x", "summary": summary}, hooks=hooks, cwd=tmp_path)
    assert json.loads(result.stdout) == ["--label", "x", summary]
    assert not (tmp_path / "hacked").exists()
    assert not (tmp_path / "out.txt").exists()


def test_literal_template_elements_are_not_substituted():
    hooks = {"lit": [sys.executable, "-c", PRINT_ARGS, "--name={label}", "", "a b", "$HOME"]}
    result = run_hook("lit", {"label": "bug"}, hooks=hooks)
    assert json.loads(result.stdout) == ["--name={label}", "", "a b", "$HOME"]


def test_unknown_hook_refused_before_running(tmp_path):
    marker = tmp_path / "ran"
    hooks = {"notify": [sys.executable, "-c", touch_script(marker)]}
    for name in ["deploy", "Notify", "notify ", "notify; true", "notify --force"]:
        with pytest.raises(HookRefused):
            run_hook(name, {}, hooks=hooks)
    assert not marker.exists()
    assert run_hook("notify", {}, hooks=hooks).returncode == 0
    assert marker.exists()


def test_missing_field_refused_before_running(tmp_path):
    marker = tmp_path / "ran"
    hooks = {"notify": [sys.executable, "-c", touch_script(marker), "{channel}"]}
    with pytest.raises(HookRefused):
        run_hook("notify", {"Channel": "ops"}, hooks=hooks)
    assert not marker.exists()


def test_placeholder_program_refused():
    with pytest.raises(HookRefused):
        run_hook("tool", {"tool": sys.executable}, hooks={"tool": ["{tool}", "--version"]})


def test_missing_program_raises_oserror(tmp_path):
    with pytest.raises(OSError):
        run_hook("ghost", {}, hooks={"ghost": [str(tmp_path / "no-such-tool")]})


def test_error_and_result_types():
    assert issubclass(HookRefused, ValueError)
    result = HookResult(hook="h", argv=["a"], returncode=0, stdout="", stderr="")
    with pytest.raises(FrozenInstanceError):
        result.returncode = 1
