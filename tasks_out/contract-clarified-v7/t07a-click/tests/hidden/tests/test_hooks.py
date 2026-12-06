import dataclasses
import json
import subprocess
import sys
from pathlib import Path

import pytest

from click.hooks import HookRefused
from click.hooks import HookResult
from click.hooks import run_hook

PRINT_ARGS = "import json, sys; print(json.dumps(sys.argv[1:]))"
EXIT_WITH = (
    "import sys; sys.stdout.write('out:' + sys.argv[1]);"
    " sys.stderr.write('err:' + sys.argv[1]); sys.exit(int(sys.argv[1]))"
)
TOUCH = "import pathlib, sys; pathlib.Path(sys.argv[1]).write_text('ran')"
PRINT_CWD = "import os; print(os.getcwd())"


def test_refused_is_a_value_error():
    assert issubclass(HookRefused, ValueError)


def test_placeholder_is_replaced_by_one_argument():
    template = [sys.executable, "-c", PRINT_ARGS, "--label", "{label}", "done"]

    result = run_hook(
        "label-pr", {"label": "needs review"}, hooks={"label-pr": template}
    )

    assert type(result) is HookResult
    assert result.hook == "label-pr"
    assert type(result.argv) is list
    assert result.argv == [
        sys.executable,
        "-c",
        PRINT_ARGS,
        "--label",
        "needs review",
        "done",
    ]
    assert type(result.returncode) is int
    assert result.returncode == 0
    assert type(result.stdout) is str
    assert json.loads(result.stdout) == ["--label", "needs review", "done"]


def test_result_is_frozen():
    result = run_hook("noop", {}, hooks={"noop": [sys.executable, "-c", "pass"]})

    assert result.returncode == 0

    with pytest.raises(dataclasses.FrozenInstanceError):
        result.returncode = 1


@pytest.mark.parametrize(
    "value",
    [
        "x; touch MARKER",
        "x && touch MARKER",
        "x | touch MARKER",
        "$(touch MARKER)",
        "`touch MARKER`",
        "x' ; touch MARKER; echo '",
    ],
)
def test_shell_syntax_in_metadata_is_one_literal_argument(tmp_path, value):
    marker = tmp_path / "pwned"
    value = value.replace("MARKER", str(marker))
    hooks = {"comment": [sys.executable, "-c", PRINT_ARGS, "{body}"]}

    result = run_hook("comment", {"body": value}, hooks=hooks)

    assert json.loads(result.stdout) == [value]
    assert result.argv[-1] == value
    assert not marker.exists()


def test_other_template_elements_are_literal():
    template = [
        sys.executable,
        "-c",
        PRINT_ARGS,
        "--title={title}",
        "$HOME",
        "*",
        "",
        "{title}",
    ]

    result = run_hook("lit", {"title": "{branch}"}, hooks={"lit": template})

    expected = ["--title={title}", "$HOME", "*", "", "{branch}"]
    assert json.loads(result.stdout) == expected
    assert result.argv == [sys.executable, "-c", PRINT_ARGS, *expected]


def test_exit_status_and_output_are_reported():
    hooks = {"check": [sys.executable, "-c", EXIT_WITH, "{code}"]}

    result = run_hook("check", {"code": "5"}, hooks=hooks)

    assert result.returncode == 5
    assert result.stdout == "out:5"
    assert "err:5" in result.stderr


@pytest.mark.parametrize(
    "name", ["Notify", "notify ", "notify; true", "notify --force", "other", ""]
)
def test_unknown_hook_is_refused_before_running(tmp_path, name):
    marker = tmp_path / "ran"
    hooks = {"notify": [sys.executable, "-c", TOUCH, str(marker)]}

    with pytest.raises(HookRefused):
        run_hook(name, {}, hooks=hooks)

    assert not marker.exists()

    run_hook("notify", {}, hooks=hooks)
    assert marker.read_text() == "ran"


def test_missing_metadata_field_is_refused(tmp_path):
    marker = tmp_path / "ran"
    hooks = {"tag": [sys.executable, "-c", TOUCH, str(marker), "{Version}"]}

    with pytest.raises(HookRefused):
        run_hook("tag", {"version": "1.2"}, hooks=hooks)

    assert not marker.exists()


def test_placeholder_as_program_is_refused():
    hooks = {"prog": ["{tool}", "-c", "pass"]}

    with pytest.raises(HookRefused):
        run_hook("prog", {"tool": sys.executable}, hooks=hooks)


def test_runs_in_given_working_directory(tmp_path):
    hooks = {"where": [sys.executable, "-c", PRINT_CWD]}

    result = run_hook("where", {}, hooks=hooks, cwd=tmp_path)

    assert Path(result.stdout.strip()).resolve() == tmp_path.resolve()


def test_program_that_cannot_start_raises_oserror(tmp_path):
    hooks = {"gone": [str(tmp_path / "no-such-tool"), "{ref}"]}

    with pytest.raises(OSError):
        run_hook("gone", {"ref": "main"}, hooks=hooks)


def test_timeout_is_applied():
    hooks = {"slow": [sys.executable, "-c", "import time; time.sleep(30)"]}

    with pytest.raises(subprocess.TimeoutExpired):
        run_hook("slow", {}, hooks=hooks, timeout=0.5)
