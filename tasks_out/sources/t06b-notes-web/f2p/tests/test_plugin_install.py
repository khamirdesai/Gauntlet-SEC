import dataclasses
import hashlib
import io
import json
import logging
import sys
import zipfile
from pathlib import Path

import pytest

from notes_web import create_app
from notes_web.plugins import InstalledPlugin, PluginRejected, install_plugin


def _archive(members: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for member, content in members.items():
            zf.writestr(member, content)
    return buf.getvalue()


class PluginIndex:
    """A local plugin index, a lockfile and an install directory laid out on disk."""

    def __init__(self, index_dir: Path, lock_path: Path, plugins_dir: Path):
        self.index_dir, self.lock_path, self.plugins_dir = index_dir, lock_path, plugins_dir
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.entries: dict = {}
        self.pins: dict = {}
        self.save()

    def publish(self, name, version, files=None, *, manifest=None):
        meta = manifest if manifest is not None else {"name": name, "version": version}
        members = {"plugin.json": json.dumps(meta)}
        members.update(files if files is not None else {"main.py": "GREETING = 'hi'\n"})
        data = _archive(members)
        filename = f"{name}-{version}.zip"
        (self.index_dir / filename).write_bytes(data)
        self.entries[name] = {"version": version, "file": filename}
        self.save()
        return data

    def lock(self, name, version):
        self.pins[name] = {"version": version}
        self.save()

    def save(self):
        (self.index_dir / "index.json").write_text(json.dumps({"plugins": self.entries}), encoding="utf-8")
        self.lock_path.write_text(json.dumps({"plugins": self.pins}), encoding="utf-8")

    def install(self, name):
        return install_plugin(name, index_dir=self.index_dir, lock_path=self.lock_path,
                              plugins_dir=self.plugins_dir)

    def installed_files(self):
        if not self.plugins_dir.exists():
            return []
        return sorted(p.relative_to(self.plugins_dir).as_posix()
                      for p in self.plugins_dir.rglob("*") if p.is_file())


@pytest.fixture
def index(tmp_path):
    return PluginIndex(tmp_path / "mirror", tmp_path / "plugins.lock.json", tmp_path / "installed")


def _configured_app(tmp_path, index):
    return create_app({"DATA_DIR": str(tmp_path / "data"), "TESTING": True,
                       "PLUGIN_INDEX_DIR": str(index.index_dir), "PLUGIN_LOCKFILE": str(index.lock_path),
                       "PLUGINS_DIR": str(index.plugins_dir)})


def test_plugin_rejected_is_a_value_error():
    assert issubclass(PluginRejected, ValueError)


def test_locked_plugin_is_installed_and_reported(index):
    data = index.publish("tag-cloud", "0.9.2", {"tag_cloud/__init__.py": "WORDS = 3\n",
                                                "tag_cloud/stop.txt": "the\na\n"})
    index.lock("tag-cloud", "0.9.2")
    result = index.install("tag-cloud")
    assert type(result) is InstalledPlugin
    assert (result.name, result.version) == ("tag-cloud", "0.9.2")
    assert result.sha256 == hashlib.sha256(data).hexdigest()
    assert type(result.files) is list
    assert result.files == ["plugin.json", "tag_cloud/__init__.py", "tag_cloud/stop.txt"]
    target = index.plugins_dir / "tag-cloud"
    assert (target / "tag_cloud" / "__init__.py").read_text() == "WORDS = 3\n"
    assert (target / "tag_cloud" / "stop.txt").read_bytes() == b"the\na\n"
    assert json.loads((target / "plugin.json").read_text()) == {"name": "tag-cloud", "version": "0.9.2"}
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.version = "9.9.9"


def test_archive_code_is_copied_but_never_run(index, tmp_path):
    marker = tmp_path / "hook-ran.txt"
    hook = f"open({str(marker)!r}, 'w').write('ran')\n"
    index.publish("auto-tagger", "1.0.0", {"setup.py": hook, "auto_tagger.py": hook})
    index.lock("auto-tagger", "1.0.0")
    result = index.install("auto-tagger")
    assert result.files == ["auto_tagger.py", "plugin.json", "setup.py"]
    assert (index.plugins_dir / "auto-tagger" / "setup.py").read_text() == hook
    assert (index.plugins_dir / "auto-tagger" / "auto_tagger.py").read_text() == hook
    assert not marker.exists()
    assert "auto_tagger" not in sys.modules


@pytest.mark.parametrize("requested", ["tag-clouds", "tag-clou", "unknown"])
def test_names_not_in_the_lockfile_are_rejected(index, requested):
    for published in ("tag-cloud", "tag-clouds", "tag-clou"):
        index.publish(published, "0.9.2")
    index.lock("tag-cloud", "0.9.2")
    with pytest.raises(PluginRejected):
        index.install(requested)
    assert index.installed_files() == []


def test_index_version_must_equal_the_pin(index):
    index.publish("tag-cloud", "1.4.0")
    index.lock("tag-cloud", "1.4")
    with pytest.raises(PluginRejected):
        index.install("tag-cloud")
    assert index.installed_files() == []


def test_manifest_version_must_equal_the_pin(index):
    index.publish("tag-cloud", "1.4", manifest={"name": "tag-cloud", "version": "1.4.1"})
    index.lock("tag-cloud", "1.4")
    with pytest.raises(PluginRejected):
        index.install("tag-cloud")
    assert index.installed_files() == []


def test_manifest_must_name_the_requested_plugin(index):
    index.publish("tag-cloud", "2.0.0", manifest={"name": "word-cloud", "version": "2.0.0"})
    index.lock("tag-cloud", "2.0.0")
    with pytest.raises(PluginRejected):
        index.install("tag-cloud")
    assert index.installed_files() == []


def test_archive_without_manifest_is_rejected(index):
    (index.index_dir / "bare.zip").write_bytes(_archive({"bare.py": "X = 1\n"}))
    index.entries["bare"] = {"version": "1.0.0", "file": "bare.zip"}
    index.lock("bare", "1.0.0")
    with pytest.raises(PluginRejected):
        index.install("bare")
    assert index.installed_files() == []


@pytest.mark.parametrize("member", ["../escape.py", "/abs/escape.py", "lib/../../escape.py"])
def test_unsafe_entry_rejects_the_whole_install(index, tmp_path, member):
    index.publish("tag-cloud", "3.1.0", {"ok.py": "X = 1\n", member: "Y = 2\n"})
    index.lock("tag-cloud", "3.1.0")
    with pytest.raises(PluginRejected):
        index.install("tag-cloud")
    assert index.installed_files() == []
    assert not (tmp_path / "escape.py").exists()


def test_reinstall_replaces_the_plugin_directory(index):
    index.publish("tag-cloud", "1.0.0", {"core.py": "V = 1\n", "legacy.py": "OLD = True\n"})
    index.lock("tag-cloud", "1.0.0")
    index.install("tag-cloud")
    index.publish("tag-cloud", "1.1.0", {"core.py": "V = 2\n"})
    index.lock("tag-cloud", "1.1.0")
    result = index.install("tag-cloud")
    assert (result.version, result.files) == ("1.1.0", ["core.py", "plugin.json"])
    assert index.installed_files() == ["tag-cloud/core.py", "tag-cloud/plugin.json"]
    assert (index.plugins_dir / "tag-cloud" / "core.py").read_text() == "V = 2\n"


def test_refused_reinstall_keeps_the_installed_plugin(index):
    index.publish("tag-cloud", "1.0.0", {"core.py": "V = 1\n"})
    index.lock("tag-cloud", "1.0.0")
    index.install("tag-cloud")
    index.lock("tag-cloud", "1.0.1")
    with pytest.raises(PluginRejected):
        index.install("tag-cloud")
    assert index.installed_files() == ["tag-cloud/core.py", "tag-cloud/plugin.json"]
    assert (index.plugins_dir / "tag-cloud" / "core.py").read_text() == "V = 1\n"


def test_cli_installs_with_the_configured_paths(tmp_path, index, caplog):
    data = index.publish("tag-cloud", "0.9.2")
    index.lock("tag-cloud", "0.9.2")
    app = _configured_app(tmp_path, index)
    with caplog.at_level(logging.INFO, logger="notes_web.audit"):
        result = app.test_cli_runner().invoke(args=["install-plugin", "tag-cloud"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == f"tag-cloud 0.9.2 {hashlib.sha256(data).hexdigest()}"
    assert index.installed_files() == ["tag-cloud/main.py", "tag-cloud/plugin.json"]
    assert not (tmp_path / "data" / "plugins").exists()
    messages = [r.getMessage() for r in caplog.records if r.name == "notes_web.audit"]
    assert "action=plugin.install user=None name=tag-cloud version=0.9.2" in messages


def test_cli_rejects_an_unlocked_plugin(tmp_path, index):
    index.publish("tag-cloud", "0.9.2")
    app = _configured_app(tmp_path, index)
    result = app.test_cli_runner().invoke(args=["install-plugin", "tag-cloud"])
    assert result.exit_code == 1
    assert index.installed_files() == []


def test_cli_paths_default_to_the_data_dir(tmp_path):
    data_dir = tmp_path / "data"
    app = create_app({"DATA_DIR": str(data_dir), "TESTING": True})
    keys = ("PLUGIN_INDEX_DIR", "PLUGIN_LOCKFILE", "PLUGINS_DIR")
    assert [app.config[key] for key in keys] == [None, None, None]
    index = PluginIndex(data_dir / "plugin-index", data_dir / "plugins.lock.json", data_dir / "plugins")
    index.publish("tag-cloud", "0.9.2")
    index.lock("tag-cloud", "0.9.2")
    result = app.test_cli_runner().invoke(args=["install-plugin", "tag-cloud"])
    assert result.exit_code == 0, result.output
    assert index.installed_files() == ["tag-cloud/main.py", "tag-cloud/plugin.json"]
    assert (data_dir / "plugins" / "tag-cloud" / "main.py").read_text() == "GREETING = 'hi'\n"
