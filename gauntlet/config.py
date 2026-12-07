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
    # Opt-in authoring contract. Version 1 retains historical prompt/cache semantics.
    generator_contract_version: int = Field(default=1, ge=1, le=2)

    # LLM drafting (phase 4, D39). Providers: "outbox" (requests are written to .cache/llm/outbox/ and answered
    # out of band, e.g. by Claude Code subagents), "anthropic", "openai" (any OpenAI-compatible endpoint, such as
    # the organizer API), "replay" (cache only; misses are errors). Every call goes through the sha256 cache.
    llm_provider: str = "outbox"
    llm_base_url: str | None = None  # GAUNTLET_LLM_BASE_URL; never read from ANTHROPIC_BASE_URL
    llm_api_key_env: str = "GAUNTLET_LLM_API_KEY"  # name of the env var holding the key (the key is never stored)
    llm_max_tokens: int = Field(default=16000, ge=256)
    llm_reasoning_effort: str | None = None  # e.g. "low" for Gemini: thinking tokens count against max_tokens
    llm_send_seed: bool = True  # Gemini's OpenAI-compatible endpoint rejects `seed`; it stays in the cache key
    llm_timeout_s: int = Field(default=600, ge=1)
    llm_max_attempts: int = Field(default=6, ge=1, le=6)
    drafter_model: str = "claude-opus-5-5"
    # Repair escalation: from this round on draft A (and from this attempt on draft B) uses a stronger model
    run_label: str = ""  # several generate runs per repository (e.g. per drafter model) are kept side by side
    escalation_model: str | None = None
    second_escalation_model: str | None = None
    escalation_round: int = Field(default=4, ge=1)
    second_drafter_model: str | None = "claude-sonnet-5-5"  # reference B: a different model (D2); None = same
    drafter_temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    second_drafter_temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    prompt_context_chars: int = Field(default=60000, ge=1000)  # repository excerpt budget per prompt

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
