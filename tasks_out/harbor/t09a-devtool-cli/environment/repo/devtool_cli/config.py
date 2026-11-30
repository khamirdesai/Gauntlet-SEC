"""devtool.toml loading and validation."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_CONFIG_NAME = "devtool.toml"
DEFAULT_STORE = ".devtool/store.db"


class ConfigError(ValueError):
    """devtool.toml is missing, unreadable or invalid."""


@dataclass(frozen=True)
class PluginSpec:
    name: str
    entry: str  # "package.module:callable"
    description: str = ""
    source: str = "config"


@dataclass(frozen=True)
class Config:
    project: str
    root: Path
    store_path: Path
    plugins: dict[str, PluginSpec] = field(default_factory=dict)
    hooks: dict[str, list[str]] = field(default_factory=dict)


def find_config(start: Path) -> Path | None:
    """Walk up from `start` looking for devtool.toml."""
    for folder in [start, *start.parents]:
        candidate = folder / DEFAULT_CONFIG_NAME
        if candidate.is_file():
            return candidate
    return None


def load_config(path: str | Path) -> Config:
    path = Path(path)
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path} is not valid TOML: {exc}") from exc

    project = data.get("project")
    if not isinstance(project, str) or not project:
        raise ConfigError(f"{path}: 'project' must be a non-empty string")
    root = path.parent.resolve()

    store = data.get("store", {})
    store_path = Path(store.get("path", DEFAULT_STORE)) if isinstance(store, dict) else None
    if store_path is None:
        raise ConfigError(f"{path}: [store] must be a table")
    if not store_path.is_absolute():
        store_path = root / store_path

    plugins: dict[str, PluginSpec] = {}
    for name, spec in data.get("plugins", {}).items():
        if not isinstance(spec, dict) or not isinstance(spec.get("entry"), str) or ":" not in spec["entry"]:
            raise ConfigError(f"{path}: plugin {name!r} needs entry = 'module:callable'")
        plugins[name] = PluginSpec(name=name, entry=spec["entry"], description=str(spec.get("description", "")))

    hooks: dict[str, list[str]] = {}
    for event, argv in data.get("hooks", {}).items():
        if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
            raise ConfigError(f"{path}: hook {event!r} must be a non-empty list of strings")
        hooks[event] = list(argv)

    return Config(project=project, root=root, store_path=store_path, plugins=plugins, hooks=hooks)
