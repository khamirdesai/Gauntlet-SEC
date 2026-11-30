import json
import os
import subprocess
import sys

import pytest

from devtool_cli.cli import main


@pytest.fixture
def run(project, monkeypatch):
    monkeypatch.chdir(project)

    def _run(*args):
        return main(list(args))

    return _run


def test_plugins_list(run, capsys):
    assert run("plugins", "list") == 0
    lines = capsys.readouterr().out.splitlines()
    assert "hello\tconfig\tPrint a greeting" in lines
    assert any(line.startswith("stats\tconfig") for line in lines)


def test_plugins_run_passes_args(run, capsys):
    assert run("plugins", "run", "hello", "devs") == 0
    assert capsys.readouterr().out == "hello devs\n"


def test_plugins_run_sees_store_only_during_run(run, capsys):
    run("records", "add", "build", "b1")
    capsys.readouterr()
    assert run("plugins", "run", "stats") == 0
    assert capsys.readouterr().out == "build: 1\n"
    assert "DEVTOOL_STORE" not in os.environ


def test_unknown_plugin_is_error(run, capsys):
    assert run("plugins", "run", "nope") == 1
    assert "unknown plugin 'nope'" in capsys.readouterr().err


def test_hooks_run_with_meta(run, capsys):
    assert run("hooks", "run", "pre-release", "--meta", "version=9.9") == 0
    assert capsys.readouterr().out == "pre-release 9.9\n"


def test_hooks_run_bad_meta_and_exit_code(run, capsys):
    assert run("hooks", "run", "pre-release", "--meta", "novalue") == 1
    assert run("hooks", "run", "fail") == 3


def test_records_add_list_delete(run, capsys):
    assert run("records", "add", "build", "b1", "--payload", '{"ok": true}') == 0
    rid = int(capsys.readouterr().out)
    assert run("records", "list", "--kind", "build") == 0
    assert capsys.readouterr().out.startswith(f"{rid}\tbuild\tb1\t")
    assert run("records", "delete", str(rid)) == 0
    assert run("records", "delete", str(rid)) == 1


def test_records_add_rejects_non_object_payload(run, capsys):
    assert run("records", "add", "build", "b1", "--payload", "[1, 2]") == 1
    assert "JSON object" in capsys.readouterr().err


def test_fixtures_load_prints_and_stores(run, project, capsys):
    (project / "builds.json").write_text(json.dumps([{"name": "b1"}, {"name": "b2"}]))
    assert run("fixtures", "load", "builds.json") == 0
    assert json.loads(capsys.readouterr().out) == [{"name": "b1"}, {"name": "b2"}]
    assert run("fixtures", "load", "builds.json", "--into-store") == 0
    assert capsys.readouterr().out == "loaded 2 records of kind builds\n"
    run("records", "list", "--kind", "builds")
    assert len(capsys.readouterr().out.splitlines()) == 2


def test_purge_command_reports_count(run, capsys):
    run("records", "add", "build", "fresh")
    capsys.readouterr()
    assert run("purge", "--kind", "build", "--older-than", "30") == 0
    assert capsys.readouterr().out == "purged 0 build records older than 30 days\n"
    assert run("purge", "--kind", "build", "--older-than", "0") == 0


def test_missing_subcommand_exits_2(run):
    with pytest.raises(SystemExit) as exc:
        run()
    assert exc.value.code == 2


def test_module_entry_point_version():
    proc = subprocess.run([sys.executable, "-m", "devtool_cli", "--version"], capture_output=True, text=True)
    assert proc.returncode == 0 and proc.stdout.strip() == "devtool 1.2.0"
