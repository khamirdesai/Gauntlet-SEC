import importlib.metadata
import textwrap

import pytest

from devtool_cli import plugins
from devtool_cli.config import ConfigError, PluginSpec, find_config, load_config
from devtool_cli.plugins import PluginError, PluginRegistry, build_registry


def test_load_config(project):
    config = load_config(project / "devtool.toml")
    assert config.project == "demo"
    assert config.store_path == project.resolve() / "state" / "store.db"
    assert sorted(config.plugins) == ["hello", "stats"]
    assert config.hooks["fail"][0] == "{python}"


def test_default_store_path(tmp_path):
    (tmp_path / "devtool.toml").write_text('project = "p"\n')
    assert load_config(tmp_path / "devtool.toml").store_path == tmp_path.resolve() / ".devtool" / "store.db"


@pytest.mark.parametrize("body, message", [
    ('name = "no project key"\n', "project"),
    ('project = "p"\n[plugins.bad]\nentry = "no_colon"\n', "module:callable"),
    ('project = "p"\n[hooks]\nbuild = "make"\n', "list of strings"),
    ('project = "p"\n[hooks]\nbuild = []\n', "list of strings"),
    ("project = [unclosed\n", "not valid TOML"),
])
def test_invalid_config_rejected(tmp_path, body, message):
    (tmp_path / "devtool.toml").write_text(body)
    with pytest.raises(ConfigError, match=message):
        load_config(tmp_path / "devtool.toml")


def test_missing_config_file(tmp_path):
    with pytest.raises(ConfigError, match="cannot read"):
        load_config(tmp_path / "devtool.toml")


def test_find_config_walks_up(project):
    nested = project / "a" / "b"
    nested.mkdir(parents=True)
    assert find_config(nested) == project / "devtool.toml"


def test_registry_register_and_sorted_names():
    reg = PluginRegistry()
    reg.register(PluginSpec("zeta", "m:f"))
    reg.register(PluginSpec("alpha", "m:f"))
    assert reg.names() == ["alpha", "zeta"]
    with pytest.raises(PluginError, match="already registered"):
        reg.register(PluginSpec("alpha", "m:g"))


def test_run_builtin_plugin(capsys):
    reg = PluginRegistry()
    reg.register(PluginSpec("hello", "devtool_cli.builtin_plugins:hello"))
    assert reg.run("hello", ["team"]) == 0
    assert capsys.readouterr().out == "hello team\n"


def test_run_plugin_from_project_module(tmp_path, monkeypatch, capsys):
    (tmp_path / "myplugins.py").write_text(textwrap.dedent("""
        def shout(args):
            print(" ".join(args).upper())
            return 7
    """))
    monkeypatch.syspath_prepend(str(tmp_path))
    reg = PluginRegistry()
    reg.register(PluginSpec("shout", "myplugins:shout"))
    assert reg.run("shout", ["quiet", "please"]) == 7
    assert capsys.readouterr().out == "QUIET PLEASE\n"


def test_unknown_and_unloadable_plugins():
    reg = PluginRegistry()
    reg.register(PluginSpec("ghost", "no_such_module_xyz:f"))
    reg.register(PluginSpec("notcallable", "devtool_cli:__version__"))
    with pytest.raises(PluginError, match="unknown plugin"):
        reg.get("missing")
    with pytest.raises(PluginError, match="cannot load"):
        reg.load("ghost")
    with pytest.raises(PluginError, match="not callable"):
        reg.load("notcallable")


def test_installed_entry_points_are_discovered(monkeypatch):
    fake = [importlib.metadata.EntryPoint("lint", "lintpkg.plugin:run", plugins.ENTRY_POINT_GROUP)]
    monkeypatch.setattr(plugins, "entry_points", lambda group: fake if group == plugins.ENTRY_POINT_GROUP else [])
    specs = plugins.discover_installed()
    assert [(s.name, s.entry, s.source) for s in specs] == [("lint", "lintpkg.plugin:run", "installed")]


def test_config_plugins_win_over_installed_with_same_name(project, monkeypatch):
    fake = [importlib.metadata.EntryPoint("hello", "elsewhere:hello", plugins.ENTRY_POINT_GROUP),
            importlib.metadata.EntryPoint("extra", "elsewhere:extra", plugins.ENTRY_POINT_GROUP)]
    monkeypatch.setattr(plugins, "entry_points", lambda group: fake)
    reg = build_registry(load_config(project / "devtool.toml"))
    assert reg.names() == ["extra", "hello", "stats"]
    assert reg.get("hello").entry == "devtool_cli.builtin_plugins:hello"
