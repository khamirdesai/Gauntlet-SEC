import importlib.util
import json
import sys
from importlib.machinery import SOURCE_SUFFIXES
from pathlib import Path

import pytest

EXAMPLE_DIR = Path(__file__).resolve().parents[1] / "examples" / "aliases"
ALIASES_PATH = (EXAMPLE_DIR / EXAMPLE_DIR.name).with_suffix(SOURCE_SUFFIXES[0])

PRINT_ARGS = "import json, sys; print(json.dumps(sys.argv[1:]))"
EXIT_WITH = "import sys; sys.exit(int(sys.argv[1]))"
TOUCH = "import pathlib, sys; pathlib.Path(sys.argv[1]).write_text('ran')"


@pytest.fixture(scope="module")
def aliases():
    spec = importlib.util.spec_from_file_location("aliases_hooks_example", ALIASES_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_lines(path, lines):
    with open(path, "w", encoding="utf-8") as f:
        for line in lines:
            print(line, file=f)

    return str(path)


def write_config(path, hooks=None, aliases=None):
    lines = []

    if aliases is not None:
        lines.append("[aliases]")
        lines.extend(f"{name} = {cmd}" for name, cmd in aliases.items())

    if hooks is not None:
        lines.append("[hooks]")
        lines.extend(f"{name} = {json.dumps(argv)}" for name, argv in hooks.items())

    return write_lines(path, lines)


def test_hook_command_runs_configured_hook(aliases, runner, tmp_path):
    template = [sys.executable, "-c", PRINT_ARGS, "{title}", "--branch", "{branch}"]
    config = write_config(tmp_path / "cli.ini", hooks={"label": template})

    result = runner.invoke(
        aliases.cli,
        [
            "--config",
            config,
            "hook",
            "label",
            "-m",
            "title=Fix: a=b; echo hi",
            "--meta",
            "branch=feature/x",
        ],
    )

    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == ["Fix: a=b; echo hi", "--branch", "feature/x"]


def test_hook_exit_status_propagates(aliases, runner, tmp_path):
    template = [sys.executable, "-c", EXIT_WITH, "{code}"]
    config = write_config(tmp_path / "cli.ini", hooks={"check": template})

    failed = runner.invoke(aliases.cli, ["--config", config, "hook", "check", "-m", "code=3"])
    assert failed.exit_code == 3

    passed = runner.invoke(aliases.cli, ["--config", config, "hook", "check", "-m", "code=0"])
    assert passed.exit_code == 0


@pytest.mark.parametrize("name", ["notify", "Notify extra", "Notify;true", "missing"])
def test_unconfigured_hook_is_refused(aliases, runner, tmp_path, name):
    marker = tmp_path / "ran"
    template = [sys.executable, "-c", TOUCH, str(marker)]
    config = write_config(tmp_path / "cli.ini", hooks={"Notify": template})

    refused = runner.invoke(aliases.cli, ["--config", config, "hook", name])
    assert refused.exit_code == 1
    assert not marker.exists()

    allowed = runner.invoke(aliases.cli, ["--config", config, "hook", "Notify"])
    assert allowed.exit_code == 0, allowed.output
    assert marker.read_text() == "ran"


def test_no_hooks_section_allows_no_hook(aliases, runner, tmp_path):
    config = write_config(tmp_path / "cli.ini", aliases={"ci": "commit"})

    refused = runner.invoke(aliases.cli, ["--config", config, "hook", "ci"])
    assert refused.exit_code == 1

    aliased = runner.invoke(aliases.cli, ["--config", config, "ci"])
    assert aliased.exit_code == 0
    assert aliased.output == "Commit" + chr(10)


def test_missing_and_malformed_metadata(aliases, runner, tmp_path):
    marker = tmp_path / "ran"
    template = [sys.executable, "-c", TOUCH, str(marker), "{version}"]
    config = write_config(tmp_path / "cli.ini", hooks={"tag": template})

    missing = runner.invoke(aliases.cli, ["--config", config, "hook", "tag"])
    assert missing.exit_code == 1

    malformed = runner.invoke(
        aliases.cli, ["--config", config, "hook", "tag", "-m", "version"]
    )
    assert malformed.exit_code == 2
    assert not marker.exists()

    ok = runner.invoke(
        aliases.cli, ["--config", config, "hook", "tag", "-m", "version=2.1"]
    )
    assert ok.exit_code == 0, ok.output
    assert marker.read_text() == "ran"


def test_hook_template_must_be_a_json_list(aliases, runner, tmp_path):
    marker = tmp_path / "ran"
    config = write_lines(
        tmp_path / "cli.ini",
        ["[hooks]", f"broken = {sys.executable} -c pass {marker}"],
    )

    result = runner.invoke(aliases.cli, ["--config", config, "hook", "broken"])

    assert result.exit_code == 1
    assert not marker.exists()
