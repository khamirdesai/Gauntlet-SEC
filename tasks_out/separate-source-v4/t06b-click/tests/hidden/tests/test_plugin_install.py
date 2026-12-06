"""Pinned plugin installs from a local plugin index, and the ``install-plugin``
command of the complex example CLI that drives them.
"""

import dataclasses
import hashlib
import importlib
import io
import json
import zipfile
from pathlib import Path

import pytest

from click.plugin_install import install_plugin
from click.plugin_install import InstalledPlugin
from click.plugin_install import PluginRejected

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
CORE_PY = "def forecast():\n    return 'rain'\n"


def _manifest(name, version):
    return json.dumps({"name": name, "version": version})


def _entries(name, version, files):
    entries = {"plugin.json": _manifest(name, version)}
    entries.update(files)
    return entries


def _zip_bytes(entries):
    buffer = io.BytesIO()

    with zipfile.ZipFile(buffer, "w") as archive:
        for entry_name, content in entries.items():
            archive.writestr(entry_name, content)

    return buffer.getvalue()


def _publish(index_dir, name, version, entries):
    """Publish an archive under ``name`` in the local index; return its bytes."""
    index_dir.mkdir(exist_ok=True)
    data = entries if isinstance(entries, bytes) else _zip_bytes(entries)
    archive_name = f"{hashlib.sha256(data).hexdigest()[:16]}.zip"
    (index_dir / archive_name).write_bytes(data)
    index_path = index_dir / "index.json"

    if index_path.exists():
        index = json.loads(index_path.read_text())
    else:
        index = {"plugins": {}}

    index["plugins"][name] = {"version": version, "file": archive_name}
    index_path.write_text(json.dumps(index))
    return data


def _write_lock(tmp_path, pins):
    plugins = {name: {"version": version} for name, version in pins.items()}
    (tmp_path / "plugins.lock.json").write_text(json.dumps({"plugins": plugins}))


def _publish_weather(tmp_path, version="3.4.1", files=None):
    if files is None:
        files = {"weather_report/core.py": CORE_PY}

    entries = _entries("weather-report", version, files)
    return _publish(tmp_path / "index", "weather-report", version, entries)


def _install(tmp_path, name="weather-report"):
    return install_plugin(
        name,
        index_dir=tmp_path / "index",
        lock_path=tmp_path / "plugins.lock.json",
        plugins_dir=tmp_path / "installed",
    )


def _snapshot(directory):
    if not directory.exists():
        return {}

    return {
        path.relative_to(directory).as_posix(): (
            path.read_bytes() if path.is_file() else None
        )
        for path in sorted(directory.rglob("*"))
    }


def test_plugin_rejected_is_a_value_error():
    assert issubclass(PluginRejected, ValueError)


def test_installs_pinned_plugin_files_as_data(tmp_path):
    marker = tmp_path / "setup-ran"
    setup_py = f"open({str(marker)!r}, 'w').write('ran')\n"
    files = {
        "setup.py": setup_py,
        "weather_report/__init__.py": "FORECAST = 'sunny'\n",
        "weather_report/core.py": CORE_PY,
    }
    data = _publish_weather(tmp_path, files=files)
    _write_lock(tmp_path, {"weather-report": "3.4.1"})

    result = _install(tmp_path)

    assert type(result) is InstalledPlugin
    assert result.name == "weather-report"
    assert result.version == "3.4.1"
    assert type(result.sha256) is str
    assert result.sha256 == hashlib.sha256(data).hexdigest()
    assert type(result.files) is list
    assert result.files == [
        "plugin.json",
        "setup.py",
        "weather_report/__init__.py",
        "weather_report/core.py",
    ]
    root = tmp_path / "installed" / "weather-report"
    assert (root / "weather_report" / "core.py").read_text() == CORE_PY
    assert (root / "setup.py").read_bytes() == setup_py.encode()
    manifest = json.loads((root / "plugin.json").read_text())
    assert manifest == {"name": "weather-report", "version": "3.4.1"}
    assert not marker.exists()


def test_accepts_string_paths_and_returns_frozen_result(tmp_path):
    _publish_weather(tmp_path)
    _write_lock(tmp_path, {"weather-report": "3.4.1"})

    result = install_plugin(
        "weather-report",
        index_dir=str(tmp_path / "index"),
        lock_path=str(tmp_path / "plugins.lock.json"),
        plugins_dir=str(tmp_path / "installed"),
    )

    assert result.files == ["plugin.json", "weather_report/core.py"]
    assert (tmp_path / "installed" / "weather-report" / "plugin.json").is_file()

    with pytest.raises(dataclasses.FrozenInstanceError):
        result.version = "9.9.9"


@pytest.mark.parametrize("requested", ["radar-map", "weather-reporter"])
def test_name_not_in_lockfile_is_rejected(tmp_path, requested):
    _publish_weather(tmp_path)
    entries = _entries(requested, "3.4.1", {"weather_report/core.py": CORE_PY})
    _publish(tmp_path / "index", requested, "3.4.1", entries)
    _write_lock(tmp_path, {"weather-report": "3.4.1"})

    with pytest.raises(PluginRejected):
        _install(tmp_path, requested)

    assert _snapshot(tmp_path / "installed") == {}


@pytest.mark.parametrize(
    ("pin", "index_version", "manifest_version"),
    [
        ("3.4", "3.4.0", "3.4.0"),
        ("3.4.0", "3.4", "3.4"),
        ("3.4.1", "3.4.1", "3.4.2"),
        ("3.4.1", ">=3.4.1", "3.4.1"),
        ("3.4.1", "v3.4.1", "v3.4.1"),
    ],
)
def test_version_must_match_pin_exactly(
    tmp_path, pin, index_version, manifest_version
):
    files = {"weather_report/core.py": CORE_PY}
    entries = _entries("weather-report", manifest_version, files)
    _publish(tmp_path / "index", "weather-report", index_version, entries)
    _write_lock(tmp_path, {"weather-report": pin})

    with pytest.raises(PluginRejected):
        _install(tmp_path)

    assert _snapshot(tmp_path / "installed") == {}


@pytest.mark.parametrize(
    "manifest",
    [
        None,
        _manifest("radar-map", "3.4.1"),
        json.dumps({"name": "weather-report"}),
        "not json",
    ],
)
def test_manifest_must_match_requested_plugin(tmp_path, manifest):
    entries = {"weather_report/core.py": CORE_PY}

    if manifest is not None:
        entries["plugin.json"] = manifest

    _publish(tmp_path / "index", "weather-report", "3.4.1", entries)
    _write_lock(tmp_path, {"weather-report": "3.4.1"})

    with pytest.raises(PluginRejected):
        _install(tmp_path)

    assert _snapshot(tmp_path / "installed") == {}


@pytest.mark.parametrize("pin", [{"version": 341}, {"version": ["3.4.1"]}])
def test_lock_entry_with_non_string_version_is_rejected(tmp_path, pin):
    _publish_weather(tmp_path)
    lock = {"plugins": {"weather-report": pin}}
    (tmp_path / "plugins.lock.json").write_text(json.dumps(lock))

    with pytest.raises(PluginRejected):
        _install(tmp_path)

    assert _snapshot(tmp_path / "installed") == {}


@pytest.mark.parametrize("kind", ["parent", "nested-parent", "absolute"])
def test_unsafe_entry_paths_are_rejected(tmp_path, kind):
    escape = tmp_path / "escape.py"
    entry_name = {
        "parent": "../escape.py",
        "nested-parent": "weather_report/../../escape.py",
        "absolute": escape.as_posix(),
    }[kind]
    files = {"weather_report/core.py": CORE_PY, entry_name: "x = 1\n"}
    _publish_weather(tmp_path, files=files)
    _write_lock(tmp_path, {"weather-report": "3.4.1"})

    with pytest.raises(PluginRejected):
        _install(tmp_path)

    assert _snapshot(tmp_path / "installed") == {}
    assert not escape.exists()


def test_symlink_entry_is_rejected(tmp_path):
    buffer = io.BytesIO()

    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("plugin.json", _manifest("weather-report", "3.4.1"))
        archive.writestr("weather_report/core.py", CORE_PY)
        link = zipfile.ZipInfo("weather_report/alias.py")
        link.external_attr = 0o120777 << 16
        archive.writestr(link, "core.py")

    _publish(tmp_path / "index", "weather-report", "3.4.1", buffer.getvalue())
    _write_lock(tmp_path, {"weather-report": "3.4.1"})

    with pytest.raises(PluginRejected):
        _install(tmp_path)

    assert _snapshot(tmp_path / "installed") == {}


def test_reinstall_replaces_previous_version(tmp_path):
    _publish_weather(tmp_path, files={"weather_report/legacy.py": "OLD = True\n"})
    _write_lock(tmp_path, {"weather-report": "3.4.1"})
    _install(tmp_path)

    _publish_weather(tmp_path, version="3.5.0")
    _write_lock(tmp_path, {"weather-report": "3.5.0"})
    result = _install(tmp_path)

    assert result.version == "3.5.0"
    assert result.files == ["plugin.json", "weather_report/core.py"]
    assert _snapshot(tmp_path / "installed" / "weather-report") == {
        "plugin.json": _manifest("weather-report", "3.5.0").encode(),
        "weather_report": None,
        "weather_report/core.py": CORE_PY.encode(),
    }


def test_refused_reinstall_keeps_installed_plugin(tmp_path):
    _publish_weather(tmp_path)
    _write_lock(tmp_path, {"weather-report": "3.4.1"})
    _install(tmp_path)
    before = _snapshot(tmp_path / "installed")

    _write_lock(tmp_path, {"weather-report": "3.5.0"})

    with pytest.raises(PluginRejected):
        _install(tmp_path)

    assert _snapshot(tmp_path / "installed") == before
    assert "weather-report/weather_report/core.py" in before


@pytest.fixture
def complex_cli(monkeypatch):
    monkeypatch.syspath_prepend(str(EXAMPLES / "complex"))
    return importlib.import_module("complex.cli").cli


@pytest.fixture
def home(tmp_path):
    path = tmp_path / "home"
    path.mkdir()
    return path


def _cli_args(tmp_path, name="weather-report"):
    return [
        "install-plugin",
        name,
        "--index",
        str(tmp_path / "index"),
        "--lock",
        str(tmp_path / "plugins.lock.json"),
    ]


def test_cli_help_lists_install_plugin_and_module_commands(runner, complex_cli):
    result = runner.invoke(complex_cli, ["--help"])

    assert result.exit_code == 0, result.output
    assert "install-plugin" in result.output
    assert "init" in result.output
    assert "status" in result.output
    assert "--plugins-dir" in result.output


def test_cli_installs_into_home_plugins_dir(tmp_path, runner, complex_cli, home):
    data = _publish_weather(tmp_path)
    _write_lock(tmp_path, {"weather-report": "3.4.1"})

    result = runner.invoke(complex_cli, ["--home", str(home), *_cli_args(tmp_path)])

    assert result.exit_code == 0, result.output
    assert "Installed weather-report 3.4.1" in result.output
    assert hashlib.sha256(data).hexdigest() in result.output
    core = home / "plugins" / "weather-report" / "weather_report" / "core.py"
    assert core.read_text() == CORE_PY


def test_cli_plugins_dir_option_overrides_default(
    tmp_path, runner, complex_cli, home
):
    _publish_weather(tmp_path)
    _write_lock(tmp_path, {"weather-report": "3.4.1"})
    custom = tmp_path / "custom-plugins"

    result = runner.invoke(
        complex_cli,
        ["--home", str(home), "--plugins-dir", str(custom), *_cli_args(tmp_path)],
    )

    assert result.exit_code == 0, result.output
    assert (custom / "weather-report" / "weather_report" / "core.py").is_file()
    assert not (home / "plugins").exists()


def test_cli_plugins_dir_from_environment(tmp_path, runner, complex_cli, home):
    _publish_weather(tmp_path)
    _write_lock(tmp_path, {"weather-report": "3.4.1"})
    custom = tmp_path / "env-plugins"

    result = runner.invoke(
        complex_cli,
        ["--home", str(home), *_cli_args(tmp_path)],
        env={"COMPLEX_PLUGINS_DIR": str(custom)},
    )

    assert result.exit_code == 0, result.output
    assert (custom / "weather-report" / "plugin.json").is_file()
    assert not (home / "plugins").exists()


def test_cli_rejects_unlocked_plugin(tmp_path, runner, complex_cli, home):
    _publish_weather(tmp_path)
    entries = _entries("radar-map", "1.0.0", {"radar_map.py": "X = 1\n"})
    _publish(tmp_path / "index", "radar-map", "1.0.0", entries)
    _write_lock(tmp_path, {"weather-report": "3.4.1"})

    result = runner.invoke(
        complex_cli, ["--home", str(home), *_cli_args(tmp_path, "radar-map")]
    )

    assert result.exit_code == 1
    assert "Installed" not in result.output
    assert _snapshot(home / "plugins") == {}
