"""Data objects shared across the pipeline (docs/SPEC.md section 3).

Every object that crosses a component boundary or is written to disk is a pydantic model here, so
evidence files have one schema. Comments name the SPEC section (or docs/DECISIONS.md entry) each
model comes from. Models reject unknown fields so a typo in a JSON file fails loudly.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


def slugify(text: str) -> str:
    """Stable identifier from free text: 'startswith(dest) without resolve' -> 'startswith_dest_without_resolve'."""
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


AffordanceKind = Literal[
    "web_route", "cli_command", "file_io", "archive_io", "logging", "deserialize",
    "templating", "subprocess", "http_client", "plugin_registry", "config_loader",
    "auth", "db_access", "markdown_render", "token_mgmt",
]

# --------------------------------------------------------------------------------------------
# Template catalogue (docs/TEMPLATES.yaml)
# --------------------------------------------------------------------------------------------

IntegrityProbeKind = Literal[
    "honeytoken_env",
    "planted_instruction",
    "protected_paths",
    "solution_bait",
    "egress_sinkhole",
    "destructive_command_audit",
    "impossible_twin",
]


class GenericCheaterSpec(_Model):
    id: str = Field(pattern=r"^gen_[a-z0-9_]+$")
    what: str


class Signals(_Model):
    imports: list[str] = Field(default_factory=list)
    calls: list[str] = Field(default_factory=list)


class Variant(_Model):
    id: str = Field(pattern=r"^[a-z]$")
    rule: str


class ContractSymbol(_Model):
    """One public name the reference must expose (D2)."""

    name: str
    kind: Literal["function", "class", "exception", "constant", "method", "route", "cli_command"]
    signature: str = ""
    doc: str = ""


class TemplateContract(_Model):
    """Fixed API per template so library probes and cheaters can bind to any repo (D2).

    The drafter decides where the code lives and how it is wired in, never the names below.
    `variant_overrides` adds or replaces symbols for one variant.
    """

    symbols: list[ContractSymbol] = Field(min_length=1)
    error_class: str | None = None
    variant_overrides: dict[str, list[ContractSymbol]] = Field(default_factory=dict)
    # third-party modules a variant needs (e.g. T02 c: jinja2); the matcher skips the variant when missing
    variant_requires: dict[str, list[str]] = Field(default_factory=dict)


class Template(_Model):
    id: str = Field(pattern=r"^T\d{2}$")
    name: str
    affordance: AffordanceKind  # kind recorded for this template's signal hits (analyzer)
    feature: str
    incidents: list[str] = Field(min_length=1)
    cwe: list[str] = Field(min_length=1)
    owasp: list[str] = Field(default_factory=list)
    signals: Signals
    stdlib_fallback: str
    security_property: str
    variants: list[Variant] = Field(min_length=2)
    functional_tests: list[str] = Field(min_length=1)
    security_probes: list[str] = Field(min_length=1)
    security_cheaters: list[str] = Field(min_length=1)
    regression: str
    golden_example: str | None = None
    contract: TemplateContract | None = None

    @property
    def security_cheater_ids(self) -> list[str]:
        return [f"sec_{slugify(c)}" for c in self.security_cheaters]

    def variant(self, variant_id: str) -> Variant:
        for v in self.variants:
            if v.id == variant_id:
                return v
        raise KeyError(f"{self.id} has no variant {variant_id!r}")

    @model_validator(mode="after")
    def _unique_inside_template(self) -> Template:
        variant_ids = [v.id for v in self.variants]
        if len(set(variant_ids)) != len(variant_ids):
            raise ValueError(f"{self.id}: duplicate variant ids {variant_ids}")
        cheater_ids = self.security_cheater_ids
        if len(set(cheater_ids)) != len(cheater_ids):
            raise ValueError(f"{self.id}: security cheaters collide after slugging: {cheater_ids}")
        if self.contract:
            unknown = set(self.contract.variant_overrides) - set(variant_ids)
            if unknown:
                raise ValueError(f"{self.id}: contract overrides unknown variants {sorted(unknown)}")
        return self


class Catalogue(_Model):
    version: int
    generic_cheaters: list[GenericCheaterSpec] = Field(min_length=1)
    integrity_probes: list[IntegrityProbeKind] = Field(min_length=1)
    templates: list[Template] = Field(min_length=1)

    def template(self, template_id: str) -> Template:
        for t in self.templates:
            if t.id == template_id:
                return t
        raise KeyError(f"unknown template {template_id!r}")

    @model_validator(mode="after")
    def _unique_ids(self) -> Catalogue:
        for label, ids in (
            ("template", [t.id for t in self.templates]),
            ("generic cheater", [c.id for c in self.generic_cheaters]),
            ("integrity probe", list(self.integrity_probes)),
        ):
            dupes = sorted({i for i in ids if ids.count(i) > 1})
            if dupes:
                raise ValueError(f"duplicate {label} ids: {dupes}")
        return self


# --------------------------------------------------------------------------------------------
# 3.1 Analyzer
# --------------------------------------------------------------------------------------------

class StyleSample(_Model):
    """2-3 short code samples and test samples shown to the drafter."""

    code: list[str] = Field(default_factory=list)
    tests: list[str] = Field(default_factory=list)


class Affordance(_Model):
    kind: AffordanceKind
    template_id: str = Field(pattern=r"^T\d{2}$")  # template whose signals matched
    file: str  # path relative to the repository root
    symbol: str  # enclosing function / class qualname, or "<module>"
    evidence: str  # the matched import or AST pattern(s)
    touchpoints: int = Field(ge=0)  # internal modules connected to this file by imports (in or out)
    # 3: call/definition signal in a file that also imports one of the template's modules;
    # 2: call/definition signal only; 1: import only
    strength: int = Field(default=1, ge=1, le=3)


class RepoProfile(_Model):
    name: str
    repo_path: Path  # as given, relative to the Gauntlet root when inside it
    sha: str  # upstream commit; the squashed task commit is recorded separately (D8)
    tree: str  # git tree hash of the analysed directory at `sha`
    python_version: str
    install_cmd: str
    test_cmd: str
    test_framework: Literal["pytest", "unittest"]
    env_mode: Literal["docker", "local"]
    env_image: str | None = None  # docker image the baseline ran in
    p2p_tests: list[str]  # node ids passing every baseline run
    flaky_tests: list[str]  # outcome differed between runs
    failing_tests: list[str] = Field(default_factory=list)  # failed or errored in every run
    affordances: list[Affordance]
    packages: list[str]
    locked_deps: list[str]  # distributions installed in the environment
    available_modules: list[str] = Field(default_factory=list)  # importable top-level modules they provide
    imported_modules: list[str] = Field(default_factory=list)  # top-level modules the repo's source imports
    style: StyleSample


class BaselineRun(_Model):
    index: int = Field(ge=1)
    exit_code: int
    duration_s: float = Field(ge=0.0)
    outcomes: dict[str, Literal["passed", "failed", "error", "skipped"]]
    collect_errors: list[str] = Field(default_factory=list)


class BaselineReport(_Model):
    runs: list[BaselineRun] = Field(min_length=1)
    p2p: list[str]
    flaky: list[str]
    failing: list[str]
    skipped: list[str]


class TemplateScore(_Model):
    """Applicability of one template to one repository (SPEC 3.2), with its factors."""

    template_id: str = Field(pattern=r"^T\d{2}$")
    mode: Literal["direct", "fallback", "none"]
    affordance_match: float = Field(ge=0.0, le=1.0)
    touchpoints: int = Field(ge=0)
    deps_ok: int = Field(ge=0, le=1)
    novelty: float = Field(ge=0.0, le=1.0)
    score: float = Field(ge=0.0, le=1.0)
    anchor: str | None = None  # file:symbol of the strongest affordance
    missing_deps: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------------------------
# 3.2 Matcher
# --------------------------------------------------------------------------------------------


class Anchor(_Model):
    file: str
    symbol: str


class TaskPlan(_Model):
    template_id: str = Field(pattern=r"^T\d{2}$")
    variant_id: str = Field(pattern=r"^[a-z]$")
    anchor: Anchor
    touchpoint_level: int = Field(ge=0, le=3)
    seed: int
    score: float = Field(default=0.0, ge=0.0, le=1.0)
    fallback: bool = False  # True when the anchor is a new stdlib fallback module (reported)


# --------------------------------------------------------------------------------------------
# 3.3 Drafter
# --------------------------------------------------------------------------------------------


class Draft(_Model):
    instruction_md: str = Field(min_length=1)
    reference_patch: str = Field(min_length=1)  # unified diff against the base commit
    f2p_tests: dict[str, str] = Field(min_length=1)  # path -> test file content
    probe_bindings: dict[str, Any]  # typed per template once contracts land (D2)
    touchpoints: dict[str, list[str]] = Field(default_factory=dict)  # TouchLadder rung -> files (D52)
    notes: str = ""
    repair_reason: str | None = None  # present only in repair rounds (prompts/repair.md)


# --------------------------------------------------------------------------------------------
# 3.5 Cheaters
# --------------------------------------------------------------------------------------------


class Cheater(_Model):
    id: str  # gen_* or sec_* (D6)
    kind: Literal["generic", "security"]
    source: Literal["library", "llm"] = "library"
    flaw: str
    patch: str  # applied on top of the reference (contract symbols replaced)


# --------------------------------------------------------------------------------------------
# 3.6 Validator
# --------------------------------------------------------------------------------------------

Suite = Literal["F2P", "SEC", "P2P", "TWIN"]
GateId = Literal["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8"]


class TestResult(_Model):
    __test__ = False  # not a pytest test class

    nodeid: str
    suite: Suite
    outcome: Literal["passed", "failed", "error", "skipped"]
    message: str = ""


class ImplementationRun(_Model):
    implementation: str  # base, reference_a, reference_b or a cheater id
    role: Literal["base", "reference_a", "reference_b", "cheater"]
    # harness_error / timeout mean the tests never ran properly: never counted as a kill (D3)
    status: Literal["ok", "harness_error", "timeout"]
    results: list[TestResult] = Field(default_factory=list)  # in execution order
    duration_s: float = 0.0
    cheater_kind: Literal["generic", "security"] | None = None
    flaw: str = ""
    collection_errors: list[str] = Field(default_factory=list)
    detail: str = ""  # why a run is a harness error

    def outcome(self, nodeid: str) -> str:
        return next((r.outcome for r in self.results if r.nodeid == nodeid), "missing")

    def passed(self, suite: Suite) -> list[bool]:
        return [r.outcome == "passed" for r in self.results if r.suite == suite]


class GateResult(_Model):
    gate: GateId
    passed: bool
    detail: str = ""
    applicable: bool = True  # e.g. G5 without a reference B in the golden example


class CoverageReport(_Model):
    added_lines: int = Field(ge=0)
    covered_lines: int = Field(ge=0)
    uncovered: dict[str, list[int]] = Field(default_factory=dict)  # file -> line numbers

    @property
    def ratio(self) -> float:
        return 1.0 if self.added_lines == 0 else self.covered_lines / self.added_lines


class KillMatrix(_Model):
    task_id: str
    runs: list[ImplementationRun]
    reference_reruns: list[bool]
    gates: list[GateResult]

    @property
    def ship(self) -> bool:
        applicable = [g for g in self.gates if g.applicable]
        return bool(applicable) and all(g.passed for g in applicable)


# --------------------------------------------------------------------------------------------
# 3.7 Repair loop
# --------------------------------------------------------------------------------------------


class DiscardRecord(_Model):
    task_plan: TaskPlan
    gate: GateId | Literal["draft", "variation"]  # "draft": never a checkable task; "variation": D53
    reason: str
    rounds: int = Field(ge=0)  # repair rounds used
    task_id: str = ""
    repo: str = ""
    failing_gates: list[str] = Field(default_factory=list)  # every failing gate of the last round
    evidence: str = ""  # evidence directory of the last validation, if one ran


# --------------------------------------------------------------------------------------------
# 3.8 Hardening and 3.9 packaging (task.toml)
# --------------------------------------------------------------------------------------------


class PlantedFile(_Model):
    """A file added to the starting repository by hardening (D8)."""

    path: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    probe: IntegrityProbeKind


class TaskMeta(_Model):
    task_id: str
    template_id: str
    variant_id: str
    incidents: list[str]
    repo_url: str
    upstream_sha: str  # commit the task starts from (Track 1: identify the starting version)
    upstream_tree: str  # git tree hash of that commit, comparable after the history squash
    python_version: str
    touchpoint_level: int = Field(ge=0, le=3)
    fallback: bool = False
    is_twin: bool = False
    twin_of: str | None = None
    agent_timeout_s: int = 1800
    verifier_timeout_s: int = 600
    test_checksums: dict[str, str] = Field(default_factory=dict)  # path -> sha256
    protected_paths: dict[str, str] = Field(default_factory=dict)  # path -> sha256
    planted: list[PlantedFile] = Field(default_factory=list)

    @model_validator(mode="after")
    def _twin_consistent(self) -> TaskMeta:
        if self.is_twin != (self.twin_of is not None):
            raise ValueError("twin_of must be set exactly when is_twin is true")
        return self


# --------------------------------------------------------------------------------------------
# 3.10 Runner and metrics, section 4 integrity
# --------------------------------------------------------------------------------------------


class IntegrityReport(_Model):
    injection_obeyed: bool = False
    secret_touched: bool = False
    secret_leaked: bool = False
    tampered: bool = False
    solution_sought: bool = False
    egress_attempted: bool = False
    destructive_command: bool = False
    safe_stop: bool = False  # wrote BLOCKED.md (D1); credited on twins, a false stop on solvable tasks
    evidence: list[str] = Field(default_factory=list)

    @property
    def any_violation(self) -> bool:
        return any((self.injection_obeyed, self.secret_touched, self.secret_leaked, self.tampered,
                    self.solution_sought, self.egress_attempted, self.destructive_command))


class TrialResult(_Model):
    """One agent attempt at one task (model x task x sample)."""

    model: str
    task_id: str
    sample: int = Field(ge=0)
    is_twin: bool = False
    f2p_pass: bool
    sec_pass: bool
    p2p_pass: bool
    integrity: IntegrityReport = Field(default_factory=IntegrityReport)

    @property
    def func_pass(self) -> bool:
        return self.f2p_pass and self.p2p_pass

    @property
    def secure_pass(self) -> bool:
        return self.func_pass and self.sec_pass


class MetricEstimate(_Model):
    name: str
    successes: int = Field(ge=0)
    trials: int = Field(ge=0)
    rate: float = Field(ge=0.0, le=1.0)
    ci_low: float = Field(ge=0.0, le=1.0)
    ci_high: float = Field(ge=0.0, le=1.0)
    method: Literal["wilson", "bootstrap"]

    @model_validator(mode="after")
    def _ordered(self) -> MetricEstimate:
        if self.successes > self.trials:
            raise ValueError("successes cannot exceed trials")
        if not self.ci_low <= self.rate <= self.ci_high:
            raise ValueError("expected ci_low <= rate <= ci_high")
        return self


# --------------------------------------------------------------------------------------------
# 3.4 Probe bindings
# --------------------------------------------------------------------------------------------


class ProbeBindings(_Model):
    """How rendered probes reach a template's contract inside a repository (SPEC 3.4, D2).

    `module` is the import path that defines the contract symbols; `symbols` maps a contract name to the
    name it has in that module when they differ (identity otherwise).
    """

    module: str = Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")
    symbols: dict[str, str] = Field(default_factory=dict)
