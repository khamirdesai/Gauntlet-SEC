"""Plugin registry: plugins from devtool.toml plus installed `devtool.plugins` entry points."""
from __future__ import annotations

from collections.abc import Callable
from importlib import import_module
from importlib.metadata import entry_points

from devtool_cli.config import Config, PluginSpec

ENTRY_POINT_GROUP = "devtool.plugins"


class PluginError(RuntimeError):
    """A plugin is unknown, duplicated or cannot be loaded."""


class PluginRegistry:
    def __init__(self) -> None:
        self._specs: dict[str, PluginSpec] = {}

    def register(self, spec: PluginSpec) -> None:
        if spec.name in self._specs:
            raise PluginError(f"plugin {spec.name!r} is already registered")
        self._specs[spec.name] = spec

    def names(self) -> list[str]:
        return sorted(self._specs)

    def get(self, name: str) -> PluginSpec:
        try:
            return self._specs[name]
        except KeyError:
            raise PluginError(f"unknown plugin {name!r}") from None

    def load(self, name: str) -> Callable[[list[str]], int | None]:
        spec = self.get(name)
        module_name, _, attr = spec.entry.partition(":")
        try:
            target = getattr(import_module(module_name), attr)
        except (ImportError, AttributeError) as exc:
            raise PluginError(f"cannot load plugin {name!r} from {spec.entry!r}: {exc}") from exc
        if not callable(target):
            raise PluginError(f"plugin {name!r} entry {spec.entry!r} is not callable")
        return target

    def run(self, name: str, args: list[str]) -> int:
        return int(self.load(name)(args) or 0)


def discover_installed() -> list[PluginSpec]:
    return [PluginSpec(name=ep.name, entry=ep.value, source="installed")
            for ep in entry_points(group=ENTRY_POINT_GROUP)]


def build_registry(config: Config | None) -> PluginRegistry:
    """Config plugins first; an installed plugin with the same name is ignored."""
    registry = PluginRegistry()
    for spec in (config.plugins.values() if config else []):
        registry.register(spec)
    for spec in discover_installed():
        if spec.name not in registry.names():
            registry.register(spec)
    return registry
