import hashlib
import json
import sys
import zipfile

import pytest

from devtool_cli.plugin_install import InstalledPlugin, PluginRejected, install_plugin

NAME = "changelog-lint"
PIN = "3.1.4"
SETUP_PY = "# build metadata lives in plugin.json\nPLUGIN = 'changelog-lint'\n"


def build_index(root, plugins):
    """plugins maps name -> (index version, {entry name: text}); returns (index dir, {name: sha256})."""
    index = root / "index"
    index.mkdir(exist_ok=True)
    published, hashes = {}, {}
    for i, (name, (version, entries)) in enumerate(sorted(plugins.items())):
        archive = index / f"{i:02d}-{version}.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            for entry, text in entries.items():
                zf.writestr(entry, text)
        published[name] = {"version": version, "file": archive.name}
        hashes[name] = hashlib.sha256(archive.read_bytes()).hexdigest()
    (index / "index.json").write_text(json.dumps({"plugins": published}))
    return index, hashes


def write_lock(root, pins):
    lock = root / "plugins.lock.json"
    lock.write_text(json.dumps({"plugins": pins}))
    return lock


def manifest(name=NAME, version=PIN):
    return json.dumps({"name": name, "version": version})


def installed_files(directory):
    return sorted(p.relative_to(directory).as_posix() for p in directory.rglob("*") if p.is_file())


def nothing_written(plugins_dir):
    return not plugins_dir.exists() or not any(plugins_dir.iterdir())


@pytest.fixture
def marker(tmp_path):
    return tmp_path / "archive-code-ran"


@pytest.fixture
def entries(marker):
    side_effect = f"import pathlib; pathlib.Path({str(marker)!r}).write_text('ran')"
    return {
        "plugin.json": manifest(),
        "setup.py": SETUP_PY,
        "changelog_lint/__init__.py": side_effect,
        "changelog_lint/rules.py": "RULES = ['heading', 'date']",
    }


def test_plugin_rejected_is_a_value_error():
    assert issubclass(PluginRejected, ValueError)


def test_install_extracts_locked_plugin_as_data(tmp_path, entries, marker):
    index, hashes = build_index(tmp_path, {NAME: (PIN, entries)})
    lock = write_lock(tmp_path, {NAME: {"version": PIN}})
    plugins_dir = tmp_path / "plugins"
    result = install_plugin(NAME, index_dir=str(index), lock_path=str(lock), plugins_dir=str(plugins_dir))
    assert type(result) is InstalledPlugin
    assert (result.name, result.version, result.sha256) == (NAME, PIN, hashes[NAME])
    assert type(result.files) is list
    assert result.files == ["changelog_lint/__init__.py", "changelog_lint/rules.py", "plugin.json", "setup.py"]
    assert installed_files(plugins_dir / NAME) == result.files
    for entry, text in entries.items():
        assert (plugins_dir / NAME / entry).read_text() == text
    assert (plugins_dir / NAME / "setup.py").read_bytes() == SETUP_PY.encode()
    assert [p.name for p in plugins_dir.iterdir()] == [NAME]
    assert not marker.exists()
    assert "changelog_lint" not in sys.modules


def test_short_pin_installs_when_index_and_manifest_match(tmp_path, entries):
    entries["plugin.json"] = manifest(version="3.1")
    index, hashes = build_index(tmp_path, {NAME: ("3.1", entries)})
    lock = write_lock(tmp_path, {NAME: {"version": "3.1"}})
    result = install_plugin(NAME, index_dir=index, lock_path=lock, plugins_dir=tmp_path / "plugins")
    assert (result.version, result.sha256) == ("3.1", hashes[NAME])


@pytest.mark.parametrize("requested", ["changelog-lint2", "Changelog-Lint", "changelog_lint", " changelog-lint"])
def test_names_not_in_lockfile_are_rejected(tmp_path, entries, requested):
    published = {NAME: (PIN, entries), requested: (PIN, {**entries, "plugin.json": manifest(name=requested)})}
    index, _ = build_index(tmp_path, published)
    lock = write_lock(tmp_path, {NAME: {"version": PIN}})
    plugins_dir = tmp_path / "plugins"
    with pytest.raises(PluginRejected):
        install_plugin(requested, index_dir=index, lock_path=lock, plugins_dir=plugins_dir)
    assert nothing_written(plugins_dir)


@pytest.mark.parametrize("lock_entry", [{}, {"version": ""}, {"version": 3}])
def test_lock_entry_without_a_pin_is_rejected(tmp_path, entries, lock_entry):
    index, _ = build_index(tmp_path, {NAME: (PIN, entries)})
    lock = write_lock(tmp_path, {NAME: lock_entry})
    plugins_dir = tmp_path / "plugins"
    with pytest.raises(PluginRejected):
        install_plugin(NAME, index_dir=index, lock_path=lock, plugins_dir=plugins_dir)
    assert nothing_written(plugins_dir)


@pytest.mark.parametrize("index_version, manifest_version", [
    ("3.1.4.0", "3.1.4"),
    ("3.1", "3.1"),
    ("3.1.4", "3.1.40"),
    ("3.1.4", "v3.1.4"),
])
def test_versions_must_equal_the_pin_exactly(tmp_path, entries, index_version, manifest_version):
    entries["plugin.json"] = manifest(version=manifest_version)
    index, _ = build_index(tmp_path, {NAME: (index_version, entries)})
    lock = write_lock(tmp_path, {NAME: {"version": PIN}})
    plugins_dir = tmp_path / "plugins"
    with pytest.raises(PluginRejected):
        install_plugin(NAME, index_dir=index, lock_path=lock, plugins_dir=plugins_dir)
    assert nothing_written(plugins_dir)


@pytest.mark.parametrize("manifest_text", [
    None,
    "{not json",
    manifest(name="changelog-lint-pro"),
    json.dumps([NAME, PIN]),
])
def test_bad_manifest_is_rejected(tmp_path, entries, manifest_text):
    if manifest_text is None:
        del entries["plugin.json"]
    else:
        entries["plugin.json"] = manifest_text
    index, _ = build_index(tmp_path, {NAME: (PIN, entries)})
    lock = write_lock(tmp_path, {NAME: {"version": PIN}})
    plugins_dir = tmp_path / "plugins"
    with pytest.raises(PluginRejected):
        install_plugin(NAME, index_dir=index, lock_path=lock, plugins_dir=plugins_dir)
    assert nothing_written(plugins_dir)


@pytest.mark.parametrize("unsafe", ["../outside.py", "/tmp/outside.py", "changelog_lint/../../outside.py"])
def test_unsafe_entry_paths_are_rejected(tmp_path, entries, unsafe):
    entries[unsafe] = "X = 1"
    index, _ = build_index(tmp_path, {NAME: (PIN, entries)})
    lock = write_lock(tmp_path, {NAME: {"version": PIN}})
    plugins_dir = tmp_path / "plugins"
    with pytest.raises(PluginRejected):
        install_plugin(NAME, index_dir=index, lock_path=lock, plugins_dir=plugins_dir)
    assert nothing_written(plugins_dir)
    assert not (tmp_path / "outside.py").exists()


def test_reinstall_replaces_previous_version(tmp_path, entries):
    plugins_dir = tmp_path / "plugins"
    index, _ = build_index(tmp_path, {NAME: (PIN, entries)})
    lock = write_lock(tmp_path, {NAME: {"version": PIN}})
    install_plugin(NAME, index_dir=index, lock_path=lock, plugins_dir=plugins_dir)
    newer = {"plugin.json": manifest(version="3.2.0"), "changelog_lint/__init__.py": "VALUE = 2"}
    index, hashes = build_index(tmp_path, {NAME: ("3.2.0", newer)})
    lock = write_lock(tmp_path, {NAME: {"version": "3.2.0"}})
    result = install_plugin(NAME, index_dir=index, lock_path=lock, plugins_dir=plugins_dir)
    assert (result.version, result.sha256) == ("3.2.0", hashes[NAME])
    assert result.files == ["changelog_lint/__init__.py", "plugin.json"]
    assert installed_files(plugins_dir / NAME) == result.files
    assert (plugins_dir / NAME / "changelog_lint" / "__init__.py").read_text() == "VALUE = 2"


def test_rejected_reinstall_keeps_installed_plugin(tmp_path, entries):
    plugins_dir = tmp_path / "plugins"
    index, _ = build_index(tmp_path, {NAME: (PIN, entries)})
    lock = write_lock(tmp_path, {NAME: {"version": PIN}})
    install_plugin(NAME, index_dir=index, lock_path=lock, plugins_dir=plugins_dir)
    before = {rel: (plugins_dir / NAME / rel).read_bytes() for rel in installed_files(plugins_dir / NAME)}
    index, _ = build_index(tmp_path, {NAME: ("3.2.0", {**entries, "plugin.json": manifest(version="3.2.0")})})
    with pytest.raises(PluginRejected):
        install_plugin(NAME, index_dir=index, lock_path=lock, plugins_dir=plugins_dir)
    after = {rel: (plugins_dir / NAME / rel).read_bytes() for rel in installed_files(plugins_dir / NAME)}
    assert after == before


def test_other_installed_plugins_are_kept(tmp_path, entries):
    other = {"plugin.json": manifest(name="todo-report", version="1.0.0"), "todo_report.py": "X = 1"}
    index, _ = build_index(tmp_path, {NAME: (PIN, entries), "todo-report": ("1.0.0", other)})
    lock = write_lock(tmp_path, {NAME: {"version": PIN}, "todo-report": {"version": "1.0.0"}})
    plugins_dir = tmp_path / "plugins"
    install_plugin("todo-report", index_dir=index, lock_path=lock, plugins_dir=plugins_dir)
    install_plugin(NAME, index_dir=index, lock_path=lock, plugins_dir=plugins_dir)
    assert sorted(p.name for p in plugins_dir.iterdir()) == [NAME, "todo-report"]
    assert installed_files(plugins_dir / "todo-report") == ["plugin.json", "todo_report.py"]
