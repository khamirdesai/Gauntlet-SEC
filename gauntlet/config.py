"""Runtime settings: models, paths, seeds and budgets.

Every field can be overridden with an environment variable named GAUNTLET_<FIELD> (for example
GAUNTLET_SEED=11 or GAUNTLET_DOCKER=false), so runs are configurable without code changes.
"""
from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

REPO_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # paths
    root: Path = REPO_ROOT
    templates_path: Path = REPO_ROOT / "docs" / "TEMPLATES.yaml"
    prompts_dir: Path = REPO_ROOT / "prompts"
    cache_dir: Path = REPO_ROOT / ".cache" / "llm"
    work_dir: Path = REPO_ROOT / "work"
    tasks_out: Path = REPO_ROOT / "tasks_out"
    evidence_dir: Path = REPO_ROOT / "evidence"

    # determinism
    seed: int = 7

    # LLM drafting (phase 4). Empty until a provider is configured; the drafter refuses to run without it.
    llm_provider: str = "anthropic"
    drafter_model: str | None = None
    second_drafter_model: str | None = None  # reference B; falls back to drafter_model (D2)

    # validation budgets
    baseline_runs: int = Field(default=3, ge=1)
    reference_reruns: int = Field(default=5, ge=1)
    repair_rounds: int = Field(default=3, ge=0)
    coverage_min: float = Field(default=0.8, ge=0.0, le=1.0)
    test_timeout_s: int = Field(default=600, ge=1)

    # sandbox
    docker: bool = True
    python_version: str = "3.12"
    base_image: str = "gauntlet-base:py3.12"

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if environ is None else environ
        overrides = {name: env[f"GAUNTLET_{name.upper()}"]
                     for name in cls.model_fields if f"GAUNTLET_{name.upper()}" in env}
        return cls.model_validate(overrides)
