import hashlib
import json
import zipfile

import pytest

from devtool_cli.cli import main
from devtool_cli.config import ConfigError, load_config

NAME = "todo-scan"
PIN = "0.9.2"
MODULE = "def run(args): return 0"
INSTALL_SECTION = """
[install]
index = "vendor/idx"
lockfile = "locks/pins.json"
plugins_dir = "ext"
"""


def publish(index_dir, name=NAME, version=PIN):
    index_dir.mkdir(parents=True, exist_ok=True)
    archive = index_dir / f"{name}.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("plugin.json", json.dumps({"name": name, "version": version}))
        zf.writestr("todo_scan.py", MODULE)
    published = {name: {"version": version, "file": archive.name}}
    (index_dir / "index.json").write_text(json.dumps({"plugins": published}))
    return hashlib.sha256(archive.read_bytes()).hexdigest()


def write_lock(path, pins):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"plugins": {name: {"version": v} for name, v in pins.items()}}))


@pytest.fixture
def run(project, monkeypatch):
    monkeypatch.chdir(project)

    def _run(*args):
        return main(list(args))

    return _run


def test_install_settings_default_to_project_paths(project):
    config = load_config(project / "devtool.toml")
    root = project.resolve()
    assert config.plugin_index == root / "plugin-index"
    assert config.plugin_lock == root / "plugins.lock.json"
    assert config.plugins_dir == root / ".devtool" / "plugins"


def test_install_settings_from_config(project):
    with (project / "devtool.toml").open("a") as fh:
        fh.write(INSTALL_SECTION)
    config = load_config(project / "devtool.toml")
    root = project.resolve()
    assert (config.plugin_index, config.plugin_lock, config.plugins_dir) == (
        root / "vendor" / "idx", root / "locks" / "pins.json", root / "ext")


@pytest.mark.parametrize("lines", [
    ("[install]", "plugins_dir = 5"),
    ("[install]", "lockfile = ''"),
    ("install = 'ext'",),
])
def test_invalid_install_settings_rejected(tmp_path, lines):
    (tmp_path / "devtool.toml").write_text("\n".join(("project = 'p'",) + lines) + "\n")
    with pytest.raises(ConfigError):
        load_config(tmp_path / "devtool.toml")


def test_cli_install_with_default_paths(run, project, capsys):
    digest = publish(project / "plugin-index")
    write_lock(project / "plugins.lock.json", {NAME: PIN})
    assert run("plugins", "install", NAME) == 0
    assert capsys.readouterr().out == f"installed {NAME} {PIN} sha256={digest}\n"
    installed = project / ".devtool" / "plugins" / NAME
    assert (installed / "todo_scan.py").read_text() == MODULE
    assert json.loads((installed / "plugin.json").read_text()) == {"name": NAME, "version": PIN}


def test_cli_install_uses_configured_paths(run, project, capsys):
    with (project / "devtool.toml").open("a") as fh:
        fh.write(INSTALL_SECTION)
    digest = publish(project / "vendor" / "idx")
    write_lock(project / "locks" / "pins.json", {NAME: PIN})
    assert run("plugins", "install", NAME) == 0
    assert capsys.readouterr().out == f"installed {NAME} {PIN} sha256={digest}\n"
    assert (project / "ext" / NAME / "todo_scan.py").read_text() == MODULE
    assert not (project / ".devtool" / "plugins").exists()


def test_cli_index_option_overrides_config(run, project, capsys):
    digest = publish(project / "mirror")
    write_lock(project / "plugins.lock.json", {NAME: PIN})
    assert run("plugins", "install", NAME, "--index", "mirror") == 0
    assert capsys.readouterr().out == f"installed {NAME} {PIN} sha256={digest}\n"
    assert (project / ".devtool" / "plugins" / NAME / "todo_scan.py").read_text() == MODULE


def test_cli_rejected_install_exits_1(run, project, capsys):
    publish(project / "plugin-index", name="todo-scanner")
    write_lock(project / "plugins.lock.json", {NAME: PIN})
    assert run("plugins", "install", "todo-scanner") == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("devtool: error:")
    assert not (project / ".devtool" / "plugins" / "todo-scanner").exists()
