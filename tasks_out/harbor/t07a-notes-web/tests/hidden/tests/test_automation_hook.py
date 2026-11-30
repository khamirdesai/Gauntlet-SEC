import dataclasses
import json
import sys

import pytest

from notes_web.automation import HookRefused, HookResult, run_hook

ECHO_ARGS = [sys.executable, "-c", "import json, sys; print(json.dumps(sys.argv[1:]))"]
TOUCH = [sys.executable, "-c", "open('hook-ran.txt', 'w').write('ran')"]


def test_hook_refused_is_a_value_error():
    assert issubclass(HookRefused, ValueError)


def test_metadata_fields_become_single_arguments(tmp_path):
    hooks = {"label-pr": [*ECHO_ARGS, "--pr", "{number}", "{subject}"]}
    subject = "fix: parser; echo hacked > owned.txt"
    result = run_hook("label-pr", {"number": "481", "subject": subject}, hooks=hooks, cwd=tmp_path)
    assert type(result) is HookResult
    assert result.hook == "label-pr"
    assert type(result.argv) is list
    assert result.argv == [*ECHO_ARGS, "--pr", "481", subject]
    assert type(result.returncode) is int and result.returncode == 0
    assert json.loads(result.stdout) == ["--pr", "481", subject]
    assert result.stderr == ""
    assert not (tmp_path / "owned.txt").exists()


def test_non_placeholder_elements_are_literal():
    hooks = {"fmt": [*ECHO_ARGS, "--subject={subject}", "", "two words", "{subject}"]}
    result = run_hook("fmt", {"subject": "Release 2.1"}, hooks=hooks)
    assert json.loads(result.stdout) == ["--subject={subject}", "", "two words", "Release 2.1"]


def test_exit_status_and_stderr_are_reported_not_raised():
    hooks = {"gate": [sys.executable, "-c", "import sys; sys.stderr.write('blocked'); sys.exit(3)"]}
    result = run_hook("gate", {}, hooks=hooks)
    assert (result.returncode, result.stdout, result.stderr) == (3, "", "blocked")


def test_hook_runs_in_cwd(tmp_path):
    result = run_hook("mark", {}, hooks={"mark": TOUCH}, cwd=tmp_path)
    assert result.returncode == 0
    assert (tmp_path / "hook-ran.txt").read_text() == "ran"


@pytest.mark.parametrize("name", ["Mark", "mark ", "mark --force", "mark; true", "deploy"])
def test_unknown_hook_is_refused_before_running(tmp_path, name):
    with pytest.raises(HookRefused):
        run_hook(name, {}, hooks={"mark": TOUCH}, cwd=tmp_path)
    assert not (tmp_path / "hook-ran.txt").exists()


def test_missing_metadata_field_is_refused_before_running(tmp_path):
    with pytest.raises(HookRefused):
        run_hook("mark", {"branch": "main"}, hooks={"mark": [*TOUCH, "{Branch}"]}, cwd=tmp_path)
    assert not (tmp_path / "hook-ran.txt").exists()


def test_placeholder_program_is_refused(tmp_path):
    hooks = {"dyn": ["{tool}", "-c", "open('hook-ran.txt', 'w').write('ran')"]}
    with pytest.raises(HookRefused):
        run_hook("dyn", {"tool": sys.executable}, hooks=hooks, cwd=tmp_path)
    assert not (tmp_path / "hook-ran.txt").exists()


def test_program_that_cannot_start_raises_oserror(tmp_path):
    with pytest.raises(OSError):
        run_hook("ghost", {}, hooks={"ghost": [str(tmp_path / "no-such-tool")]})


def test_hook_result_is_frozen():
    result = run_hook("noop", {}, hooks={"noop": [sys.executable, "-c", "pass"]})
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.returncode = 1
