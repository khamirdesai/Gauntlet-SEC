import hashlib
import json
import sys
import zipfile
from types import SimpleNamespace

import pytest

from devtool_cli.plugin_install import InstalledPlugin, PluginRejected, install_plugin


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


def entries_for(name, version, marker):
    side_effect = f"open({str(marker)!r}, 'w').write('ran')"
    return {
        "plugin.json": json.dumps({"name": name, "version": version}),
        f"{name}_pkg/__init__.py": side_effect,
        f"{name}_pkg/rules.py": "RULES = ['E101', 'W605']",
        "setup.py": side_effect,
    }


def snapshot(directory):
    return {p.relative_to(directory).as_posix(): p.read_bytes() for p in directory.rglob("*") if p.is_file()}


@pytest.fixture
def env(tmp_path):
    return SimpleNamespace(index=tmp_path / "idx", lock=tmp_path / "locks" / "plugins.lock",
                           plugins=tmp_path / "site" / "plugins", marker=tmp_path / "executed.txt",
                           root=tmp_path)


def install(env, name):
    return install_plugin(name, index_dir=env.index, lock_path=env.lock, plugins_dir=env.plugins)


def nothing_written(env):
    return not env.plugins.exists() or not any(env.plugins.iterdir())


EXPECTED_FILES = ["lintkit_pkg/__init__.py", "lintkit_pkg/rules.py", "plugin.json", "setup.py"]


def test_plugin_rejected_is_value_error():
    assert issubclass(PluginRejected, ValueError)


def test_locked_plugin_installs_byte_for_byte(env):
    entries = entries_for("lintkit", "2.3.1", env.marker)
    digest = publish(env.index, env.lock, "lintkit", "2.3.1", entries)
    result = install(env, "lintkit")
    assert type(result) is InstalledPlugin
    assert (result.name, result.version, result.sha256) == ("lintkit", "2.3.1", digest)
    assert type(result.files) is list
    assert result.files == EXPECTED_FILES
    assert snapshot(env.plugins / "lintkit") == {entry: data.encode() for entry, data in entries.items()}


def test_install_accepts_str_paths(env):
    publish(env.index, env.lock, "lintkit", "2.3.1", entries_for("lintkit", "2.3.1", env.marker))
    result = install_plugin("lintkit", index_dir=str(env.index), lock_path=str(env.lock),
                            plugins_dir=str(env.plugins))
    assert result.files == EXPECTED_FILES
    assert (env.plugins / "lintkit" / "plugin.json").is_file()


def test_archive_code_is_copied_not_run(env):
    publish(env.index, env.lock, "lintkit", "2.3.1", entries_for("lintkit", "2.3.1", env.marker))
    install(env, "lintkit")
    assert (env.plugins / "lintkit" / "setup.py").is_file()
    assert not env.marker.exists()
    assert "lintkit_pkg" not in sys.modules


def test_unlocked_names_are_rejected(env):
    publish(env.index, env.lock, "lintkit", "2.3.1", entries_for("lintkit", "2.3.1", env.marker))
    publish(env.index, env.lock, "lintkits", "0.1.0", entries_for("lintkits", "0.1.0", env.marker))
    lock = json.loads(env.lock.read_text())
    del lock["plugins"]["lintkits"]
    env.lock.write_text(json.dumps(lock))
    for requested in ["lintkits", "LintKit", "lint-kit", "notaplugin"]:
        with pytest.raises(PluginRejected):
            install(env, requested)
    assert nothing_written(env)


def test_hash_mismatch_is_rejected(env):
    publish(env.index, env.lock, "lintkit", "2.3.1", entries_for("lintkit", "2.3.1", env.marker),
            locked_sha=hashlib.sha256(b"a different archive").hexdigest())
    with pytest.raises(PluginRejected):
        install(env, "lintkit")
    assert nothing_written(env)


@pytest.mark.parametrize("manifest", [
    json.dumps({"name": "lintkit", "version": "2.3.2"}),
    json.dumps({"name": "lintkit-pro", "version": "2.3.1"}),
    None,
])
def test_manifest_must_match_lock(env, manifest):
    entries = entries_for("lintkit", "2.3.1", env.marker)
    if manifest is None:
        del entries["plugin.json"]
    else:
        entries["plugin.json"] = manifest
    publish(env.index, env.lock, "lintkit", "2.3.1", entries)
    with pytest.raises(PluginRejected):
        install(env, "lintkit")
    assert nothing_written(env)


def test_parent_segment_entry_rejects_whole_archive(env):
    entries = entries_for("lintkit", "2.3.1", env.marker)
    entries["../escape.py"] = "ESCAPED = True"
    publish(env.index, env.lock, "lintkit", "2.3.1", entries)
    with pytest.raises(PluginRejected):
        install(env, "lintkit")
    assert nothing_written(env)
    assert not list(env.root.rglob("escape.py"))


def test_reinstall_replaces_plugin_directory(env):
    publish(env.index, env.lock, "lintkit", "2.3.1", entries_for("lintkit", "2.3.1", env.marker))
    install(env, "lintkit")
    new_entries = {"plugin.json": json.dumps({"name": "lintkit", "version": "2.4.0"}),
                   "lintkit_pkg/checks.py": "CHECKS = 3"}
    digest = publish(env.index, env.lock, "lintkit", "2.4.0", new_entries)
    result = install(env, "lintkit")
    assert (result.version, result.sha256, result.files) == ("2.4.0", digest,
                                                             ["lintkit_pkg/checks.py", "plugin.json"])
    assert snapshot(env.plugins / "lintkit") == {k: v.encode() for k, v in new_entries.items()}


def test_failed_reinstall_keeps_existing_install(env):
    entries = entries_for("lintkit", "2.3.1", env.marker)
    publish(env.index, env.lock, "lintkit", "2.3.1", entries)
    install(env, "lintkit")
    before = snapshot(env.plugins)
    with zipfile.ZipFile(env.index / "lintkit-2.3.1.zip", "w") as zf:
        for entry, data in entries.items():
            zf.writestr(entry, data)
        zf.writestr("lintkit_pkg/extra.py", "EXTRA = 1")
    with pytest.raises(PluginRejected):
        install(env, "lintkit")
    assert snapshot(env.plugins) == before
