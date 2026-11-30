import hashlib
import json
import zipfile

import pytest

from devtool_cli.cli import main
from devtool_cli.config import ConfigError, load_config
from devtool_cli.plugin_install import InstalledPlugin
from devtool_cli.store import Store


def publish(index_dir, lock_path, name, version, entries, locked_sha=None):
    """Put a zip archive for `name` into the index and pin it in the lockfile; return its sha256."""
    index_dir.mkdir(parents=True, exist_ok=True)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    archive = index_dir / f"{name}-{version}.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        for entry, data in entries.items():
            zf.writestr(entry, data)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    index_file = index_dir / "index.json"
    index = json.loads(index_file.read_text()) if index_file.exists() else {"plugins": {}}
    index["plugins"][name] = {"version": version, "file": archive.name}
    index_file.write_text(json.dumps(index))
    lock = json.loads(lock_path.read_text()) if lock_path.exists() else {"plugins": {}}
    lock["plugins"][name] = {"version": version, "sha256": locked_sha or digest}
    lock_path.write_text(json.dumps(lock))
    return digest


def entries_for(name, version):
    return {
        "plugin.json": json.dumps({"name": name, "version": version}),
        f"{name}/__init__.py": "def run(args):\n    return 0\n",
        f"{name}/README.txt": "Formats things.\n",
    }


@pytest.fixture
def run(project, monkeypatch):
    monkeypatch.chdir(project)

    def _run(*args):
        return main(list(args))

    return _run


def test_install_paths_default_to_project_folders(project):
    config = load_config(project / "devtool.toml")
    root = project.resolve()
    assert config.plugin_index == root / "plugin-index"
    assert config.plugin_lock == root / "devtool.lock"
    assert config.plugins_dir == root / ".devtool" / "plugins"


@pytest.mark.parametrize("body", ['[install]\ndir = 5\n', '[install]\nlockfile = ""\n', 'install = "vendor"\n'])
def test_invalid_install_section_rejected(tmp_path, body):
    (tmp_path / "devtool.toml").write_text('project = "p"\n' + body)
    with pytest.raises(ConfigError):
        load_config(tmp_path / "devtool.toml")


def test_plugins_install_with_default_paths(run, project, capsys):
    entries = entries_for("fmtpro", "0.9.2")
    digest = publish(project / "plugin-index", project / "devtool.lock", "fmtpro", "0.9.2", entries)
    assert run("plugins", "install", "fmtpro") == 0
    assert capsys.readouterr().out == f"installed fmtpro 0.9.2 sha256={digest}\n"
    target = project / ".devtool" / "plugins" / "fmtpro"
    for entry, data in entries.items():
        assert (target / entry).read_bytes() == data.encode()


def test_install_section_changes_index_lockfile_and_target(run, project):
    toml = project / "devtool.toml"
    toml.write_text(toml.read_text() + '\n[install]\nindex = "vendor/index"\nlockfile = "locks/plugins.lock"\n'
                    'dir = "ext/plugins"\n')
    assert load_config(toml).plugins_dir == project.resolve() / "ext" / "plugins"
    entries = entries_for("fmtpro", "0.9.2")
    publish(project / "vendor" / "index", project / "locks" / "plugins.lock", "fmtpro", "0.9.2", entries)
    assert run("plugins", "install", "fmtpro") == 0
    installed = project / "ext" / "plugins" / "fmtpro" / "plugin.json"
    assert installed.read_bytes() == entries["plugin.json"].encode()
    assert not (project / ".devtool" / "plugins").exists()


def test_install_is_stored_and_read_back(run, project, capsys):
    entries = entries_for("fmtpro", "0.9.2")
    digest = publish(project / "plugin-index", project / "devtool.lock", "fmtpro", "0.9.2", entries)
    assert run("plugins", "install", "fmtpro") == 0
    expected = {"name": "fmtpro", "version": "0.9.2", "sha256": digest, "files": sorted(entries)}
    with Store(load_config(project / "devtool.toml").store_path) as store:
        records = store.list("plugin-install")
    assert [(r.name, r.payload) for r in records] == [
        ("fmtpro", {"version": "0.9.2", "sha256": digest, "files": sorted(entries)})]
    capsys.readouterr()
    assert run("plugins", "installed") == 0
    listed = json.loads(capsys.readouterr().out)
    assert listed == [expected]
    assert InstalledPlugin(**listed[0]) == InstalledPlugin("fmtpro", "0.9.2", digest, sorted(entries))


def test_plugins_installed_shows_latest_install_per_plugin(run, project, capsys):
    index, lock = project / "plugin-index", project / "devtool.lock"
    publish(index, lock, "fmtpro", "0.9.2", entries_for("fmtpro", "0.9.2"))
    publish(index, lock, "docgen", "1.0.0", entries_for("docgen", "1.0.0"))
    assert run("plugins", "install", "fmtpro") == 0
    assert run("plugins", "install", "docgen") == 0
    newer = publish(index, lock, "fmtpro", "1.0.1", entries_for("fmtpro", "1.0.1"))
    assert run("plugins", "install", "fmtpro") == 0
    capsys.readouterr()
    assert run("plugins", "installed") == 0
    listed = json.loads(capsys.readouterr().out)
    assert [(item["name"], item["version"]) for item in listed] == [("docgen", "1.0.0"), ("fmtpro", "1.0.1")]
    assert listed[1]["sha256"] == newer


def test_rejected_install_exit_code_and_message(run, project, capsys):
    publish(project / "plugin-index", project / "devtool.lock", "fmtpro", "0.9.2", entries_for("fmtpro", "0.9.2"),
            locked_sha="0" * 64)
    assert run("plugins", "install", "fmtpro") == 4
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("devtool: plugin rejected: ")
    assert not (project / ".devtool" / "plugins" / "fmtpro").exists()
    assert run("plugins", "install", "fmtpro-extra") == 4
    assert capsys.readouterr().err.startswith("devtool: plugin rejected: ")
    assert run("plugins", "installed") == 0
    assert json.loads(capsys.readouterr().out) == []
