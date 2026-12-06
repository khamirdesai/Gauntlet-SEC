"""Harbor's native Codex with an official-registry installer that needs no NVM download.

Harbor imports this module in its own Python environment, where its Codex integration is available.
Authentication, agent execution and trajectory parsing are inherited unchanged.
"""
from __future__ import annotations

from harbor.agents.installed.codex import Codex
from harbor.environments.base import BaseEnvironment

CODEX_VERSION = "0.174.0"
NPM_REGISTRY = "https://registry.npmjs.org"
INSTALL_COMMAND = (
    "set -euo pipefail; "
    "npm install --global --prefix /usr/local "
    f"@openai/codex@{CODEX_VERSION} --registry={NPM_REGISTRY} "
    "--fetch-retries=2 --fetch-timeout=60000 "
    "--fetch-retry-mintimeout=1000 --fetch-retry-maxtimeout=5000 "
    "--no-fund --no-audit && codex --version"
)


class GauntletCodex(Codex):
    """Use Debian's Node (Codex requires Node >=16) and the pinned official npm package."""

    async def install(self, environment: BaseEnvironment) -> None:
        if self._version not in (None, CODEX_VERSION):
            raise ValueError(f"Gauntlet's native Codex installer is pinned to {CODEX_VERSION}")
        self._version = CODEX_VERSION
        if await self._installed_codex_satisfies_version(environment):
            return
        await self.ensure_system_dependencies(environment, ("curl", "bash", "nodejs", "npm", "ripgrep"))
        await self.exec_as_root(environment, command=INSTALL_COMMAND)
        if not await self._installed_codex_satisfies_version(environment):
            raise RuntimeError("The pinned Codex installation did not report its expected version")
