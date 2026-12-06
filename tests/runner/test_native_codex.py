"""Exercise the custom installer without installing Harbor or running package/network commands."""
import asyncio
import importlib.util
import sys
import types
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from gauntlet.runner import cli_agent


@pytest.fixture
def native_module(monkeypatch):
    # The integration is imported by Harbor's separate runtime, not by Gauntlet's dependency environment.
    fake_codex = types.ModuleType("harbor.agents.installed.codex")
    fake_codex.Codex = type("Codex", (), {})
    fake_environment = types.ModuleType("harbor.environments.base")
    fake_environment.BaseEnvironment = object
    monkeypatch.setitem(sys.modules, "harbor.agents.installed.codex", fake_codex)
    monkeypatch.setitem(sys.modules, "harbor.environments.base", fake_environment)
    path = Path(cli_agent.__file__).with_name("native_codex.py")
    spec = importlib.util.spec_from_file_location("test_gauntlet_native_codex", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_installer_uses_official_pinned_package_and_verifies_version(native_module):
    instance = native_module.GauntletCodex()
    instance._version = None
    instance._installed_codex_satisfies_version = AsyncMock(side_effect=[False, True])
    instance.ensure_system_dependencies = AsyncMock()
    instance.exec_as_root = AsyncMock()
    environment = object()
    asyncio.run(instance.install(environment))
    assert instance._version == native_module.CODEX_VERSION == cli_agent._CODEX_VERSION == "0.174.0"
    instance.ensure_system_dependencies.assert_awaited_once_with(
        environment, ("curl", "bash", "nodejs", "npm", "ripgrep"))
    command = instance.exec_as_root.await_args.kwargs["command"]
    assert "npm install --global --prefix /usr/local @openai/codex@0.174.0" in command
    assert "--registry=https://registry.npmjs.org" in command
    assert "--fetch-retries=2" in command and "--fetch-timeout=60000" in command
    assert "nvm" not in command and "nodejs.org" not in command and "latest" not in command
    assert instance._installed_codex_satisfies_version.await_count == 2


def test_installer_preserves_existing_exact_version(native_module):
    instance = native_module.GauntletCodex()
    instance._version = native_module.CODEX_VERSION
    instance._installed_codex_satisfies_version = AsyncMock(return_value=True)
    instance.ensure_system_dependencies = AsyncMock()
    instance.exec_as_root = AsyncMock()
    asyncio.run(instance.install(object()))
    instance.ensure_system_dependencies.assert_not_awaited()
    instance.exec_as_root.assert_not_awaited()


@pytest.mark.parametrize("version", ["latest", "0.157.1", "0.174.0; host-command"])
def test_installer_rejects_different_or_untrusted_version_before_commands(native_module, version):
    instance = native_module.GauntletCodex()
    instance._version = version
    instance._installed_codex_satisfies_version = AsyncMock()
    with pytest.raises(ValueError, match="pinned"):
        asyncio.run(instance.install(object()))
    instance._installed_codex_satisfies_version.assert_not_awaited()


def test_installer_wrong_returned_version_fails_closed(native_module):
    instance = native_module.GauntletCodex()
    instance._version = None
    instance._installed_codex_satisfies_version = AsyncMock(return_value=False)
    instance.ensure_system_dependencies = AsyncMock()
    instance.exec_as_root = AsyncMock()
    with pytest.raises(RuntimeError, match="expected version"):
        asyncio.run(instance.install(object()))
