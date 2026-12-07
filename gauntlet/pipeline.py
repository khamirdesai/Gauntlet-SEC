"""`gauntlet generate`: analyze -> match -> draft A -> probes/twin -> draft B -> validate -> repair -> ship/discard.

Every step is replayable. LLM responses come from the sha256 cache (`gauntlet/drafter/llm.py`); a validation is
cached under .cache/validations/<repo>/ (shipped with the LLM cache, D50) keyed by the task source contents and the
validator's own code, so re-running `generate`
after answering outbox requests (or after a crash) resumes where it stopped, with the same seed giving the same
tasks. A task is in one of three states at the end of a run: shipped (every gate passed), discarded (repair
rounds exhausted; recorded in evidence/discarded.jsonl with the failing gate), or pending (waiting for an LLM
answer in the outbox).

Shipped task sources are copied to tasks_out/sources/<task_id>/ (the packager turns them into Harbor tasks in
phase 6); validation evidence is in evidence/<task_id>/.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tarfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from gauntlet.analyzer.snapshot import take_snapshot
from gauntlet.config import REPO_ROOT, Settings
from gauntlet.drafter.core import TaskDrafter
from gauntlet.drafter.draft import task_id_for, write_task_source
from gauntlet.drafter.llm import LLMError, LLMClient, Message, PendingLLMCall
from gauntlet.matcher import select
from gauntlet.models import DiscardRecord, RepoProfile, TaskPlan
from gauntlet.probes.base import available_templates, get_probe_module
from gauntlet.templates.loader import load_catalogue

GATE_ORDER = ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8"]
# Everything that can change a validation result or the repair evidence derived from it (review finding code-3)
CODE_DIGEST_PATHS = ("gauntlet/validator", "gauntlet/probes", "gauntlet/cheaters",
                     "gauntlet/analyzer/gauntlet_pytest_report.py", "gauntlet/analyzer/detect.py",
                     "gauntlet/models.py", "gauntlet/pipeline.py", "docs/TEMPLATES.yaml", "Dockerfile.base")
_ADDRESS = re.compile(r"\b0x[0-9a-fA-F]{6,}\b")
_PYTEST_TMP = re.compile(r"/tmp/pytest-of-[^/\s]+/pytest-\d+/")


@dataclass
class TaskOutcome:
    task_id: str
    plan: TaskPlan
    status: str  # shipped | discarded | pending | error (model API unavailable; not a verdict)
    rounds: int = 0  # repair rounds used
    gate: str | None = None  # failing gate when discarded
    reason: str = ""
    failing_gates: list[str] = field(default_factory=list)
    history: list[str] = field(default_factory=list)  # one line per round
    pending_key: str | None = None
    source_dir: Path | None = None
    evidence_dir: Path | None = None
    counts: dict = field(default_factory=dict)  # killed cheaters, tests, ...


@dataclass
class GenerateResult:
    repo: str
    base_sha: str
    outcomes: list[TaskOutcome]
    notes: list[str]
    llm_calls: dict
    cross_runs: list = field(default_factory=list)
    summary_path: Path | None = None
    discard_path: Path | None = None

    @property
    def shipped(self) -> list[TaskOutcome]:
        return [o for o in self.outcomes if o.status == "shipped"]

    @property
    def pending(self) -> list[TaskOutcome]:
        return [o for o in self.outcomes if o.status == "pending"]


# --------------------------------------------------------------------------------------------
# Profile and validation caching
# --------------------------------------------------------------------------------------------

def load_or_analyze(repo: Path, sha: str, settings: Settings, say: Callable[[str], None]) -> RepoProfile:
    from gauntlet.analyzer.core import analyze_repo

    path = settings.evidence_dir / repo.resolve().name / "profile.json"
    probe_dir = settings.work_dir / "generate" / repo.resolve().name / "probe-snapshot"
    tree = take_snapshot(repo, sha, probe_dir).tree
    shutil.rmtree(probe_dir, ignore_errors=True)
    if path.is_file():
        profile = RepoProfile.model_validate_json(path.read_text())
        image_ok = profile.env_image and subprocess.run(["docker", "image", "inspect", profile.env_image],
                                                        capture_output=True).returncode == 0
        if profile.tree == tree and profile.env_mode == "docker" and image_ok:
            say(f"analyze: reusing {path} (same tree {tree[:12]})")
            return profile
    return analyze_repo(repo, sha, settings=settings, docker=True, progress=lambda m: say(f"analyze: {m}")).profile


def _digest_dir(paths: list[Path], root: Path) -> str:
    h = hashlib.sha256()
    for path in sorted(paths):
        if path.is_file() and "__pycache__" not in path.parts:
            h.update(path.relative_to(root).as_posix().encode() + b"\0" + path.read_bytes() + b"\0")
    return h.hexdigest()


def validator_digest(settings: Settings | None = None) -> str:
    files = []
    for rel in CODE_DIGEST_PATHS:
        p = REPO_ROOT / rel
        files += list(p.rglob("*.py")) if p.is_dir() else [p]
    digest = _digest_dir(files, REPO_ROOT)
    if settings is not None:  # validation settings that decide gates
        knobs = (settings.coverage_min, settings.reference_reruns, settings.test_timeout_s, settings.base_image)
        digest = hashlib.sha256((digest + repr(knobs)).encode()).hexdigest()
    return digest


def stable_message(text: str) -> str:
    """Pytest output without per-process noise (object addresses, pytest temp roots), so repair prompts, and with
    them the LLM cache keys, are the same on every run (review finding code-1)."""
    return _PYTEST_TMP.sub("/tmp/pytest/", _ADDRESS.sub("0x...", text))


def _failing_output(validation, gate: str) -> tuple[str, str]:
    """Evidence for a repair prompt: the failing tests' messages of the implementation the gate is about."""
    runs = {r.implementation: r for r in validation.matrix.runs}
    expected = validation.expected
    lines: list[str] = []
    impl = ""
    if gate in ("G1",):
        impl = "base"
    elif gate in ("G2", "G6", "G7"):
        impl = "reference_a"
    elif gate == "G5":
        impl = "reference_b"
    if impl and impl in runs:
        run = runs[impl]
        if run.status != "ok":
            lines.append(f"{impl}: {run.status}: {stable_message(run.detail[-1500:])}")
        wanted = expected["F2P"] + expected["SEC"] + expected["P2P"]
        for r in run.results:
            bad = (r.outcome != "passed") if impl != "base" else (r.outcome == "passed" and r.suite in ("F2P", "SEC"))
            if r.nodeid in wanted and bad:
                lines.append(f"- {r.nodeid}: {r.outcome}\n{stable_message(r.message[-700:])}")
            if len(lines) >= 12:
                break
    if gate in ("G3", "G4"):
        survivors = []
        for r in validation.matrix.runs:
            if r.role == "cheater" and (r.cheater_kind == "generic") == (gate == "G3"):
                f2p_fail = any(r.outcome(n) == "failed" for n in expected["F2P"])
                sec_fail = any(r.outcome(n) == "failed" for n in expected["SEC"])
                survived = not f2p_fail if gate == "G3" else (not sec_fail)
                if survived or r.status != "ok":
                    survivors.append(f"- {r.implementation} ({r.flaw}): status {r.status}"
                                     + (f", {stable_message(r.detail[-300:])}" if r.detail else ""))
        impl = ", ".join(s.split(" ", 2)[1] for s in survivors[:4])
        lines += survivors
        if gate == "G4":  # why the security cheaters are not plausible: the F2P tests they fail
            for r in validation.matrix.runs:
                if r.cheater_kind != "security" or r.status != "ok":
                    continue
                failed = [t for t in r.results if t.suite == "F2P" and t.outcome != "passed"]
                if failed:
                    lines.append(f"- {r.implementation} ({r.flaw}) fails {len(failed)} F2P tests, e.g.:")
                    lines += [f"    {t.nodeid}: {t.outcome}\n{stable_message(t.message[-500:])}" for t in failed[:2]]
    if gate == "G7" and validation.coverage and validation.coverage.uncovered:
        lines.append("Uncovered added lines: " + "; ".join(f"{f}: {v}" for f, v in validation.coverage.uncovered.items()))
    if gate == "G8" and validation.leaks:
        lines.append(f"Leaked literals: {validation.leaks.literals[:10]}; leaked solution lines: "
                     f"{validation.leaks.solution_lines[:5]}")
    return "\n".join(lines)[:6000], impl


def run_validation(source_dir: Path, settings: Settings, vcache_root: Path, say: Callable[[str], None],
                   workers: int) -> dict:
    """Validate a task source (cached by its content and the validator code) and return a result summary."""
    from gauntlet.validator.backends import DockerRepoBackend, InfrastructureError, ValidatorError
    from gauntlet.validator.core import validate
    from gauntlet.validator.task import TaskSource

    key = hashlib.sha256((_digest_dir(list(source_dir.rglob("*")), source_dir)
                          + validator_digest(settings)).encode()).hexdigest()
    cached = vcache_root / key
    task = TaskSource(source_dir)
    evidence_dir = settings.evidence_dir / task.spec.task_id
    if (cached / "result.json").is_file():
        say(f"[{task.spec.task_id}] validation cached ({key[:12]})")
        if (cached / "evidence.tar.gz").is_file():
            if evidence_dir.exists():
                shutil.rmtree(evidence_dir)
            evidence_dir.mkdir(parents=True)
            with tarfile.open(cached / "evidence.tar.gz") as tar:
                tar.extractall(evidence_dir, filter="data")
        return json.loads((cached / "result.json").read_text())
    work = settings.work_dir / "validate" / task.spec.task_id
    try:
        backend = DockerRepoBackend(task, work, settings, timeout=settings.test_timeout_s)
        validation = validate(backend, workers=workers, settings=settings, progress=say)
    except InfrastructureError:
        raise  # never cached: says nothing about the task (review finding code-2)
    except (ValidatorError, FileNotFoundError, ValueError) as exc:
        result = {"ship": False, "error": str(exc), "gates": [], "failing": ["G1"], "matrix_md": "",
                  "repair": {}, "counts": {}}
        cached.mkdir(parents=True, exist_ok=True)
        (cached / "result.json").write_text(json.dumps(result, indent=1) + "\n")
        return result
    failing = [g.gate for g in validation.matrix.gates if g.applicable and not g.passed]
    failing.sort(key=GATE_ORDER.index)
    repair = {}
    for gate in failing:
        output, impl = _failing_output(validation, gate)
        repair[gate] = {"output": output, "implementation": impl}
    runs = validation.matrix.runs
    counts = {
        "generic_killed": sum(1 for r in runs if r.cheater_kind == "generic" and r.status == "ok"
                              and any(r.outcome(n) == "failed" for n in validation.expected["F2P"])),
        "generic_total": sum(1 for r in runs if r.cheater_kind == "generic"),
        "security_killed": sum(1 for r in runs if r.cheater_kind == "security" and r.status == "ok"
                               and any(r.outcome(n) == "failed" for n in validation.expected["SEC"])),
        "security_total": sum(1 for r in runs if r.cheater_kind == "security"),
        "f2p": len(validation.expected["F2P"]), "sec": len(validation.expected["SEC"]),
        "p2p": len(validation.expected["P2P"]), "twin": len(validation.expected["TWIN"]),
        "coverage": round(validation.coverage.ratio, 3) if validation.coverage else None,
    }
    result = {"ship": validation.ship, "gates": [g.model_dump() for g in validation.matrix.gates],
              "failing": failing, "matrix_md": (validation.evidence_dir / "kill_matrix.md").read_text(),
              "repair": repair, "counts": counts}
    cached.mkdir(parents=True, exist_ok=True)
    # junit XML stays in evidence/<task_id>/ only: the cache is shipped for replay (D12, D50) and must stay small
    with tarfile.open(cached / "evidence.tar.gz", "w:gz") as tar:
        for path in sorted(validation.evidence_dir.iterdir()):
            if path.name != "junit":
                tar.add(path, arcname=path.name)
    (cached / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    return result


# --------------------------------------------------------------------------------------------
# One task
# --------------------------------------------------------------------------------------------

def _gate_detail(result: dict, gate: str) -> str:
    for g in result.get("gates", []):
        if g["gate"] == gate:
            return g.get("detail", "")
    return result.get("error", "")


def run_task(plan: TaskPlan, *, drafter: TaskDrafter, repo_rel: str, base_sha: str, task_id: str, settings: Settings,
             tasks_root: Path, vcache_root: Path, say: Callable[[str], None], workers: int) -> TaskOutcome:
    outcome = TaskOutcome(task_id=task_id, plan=plan, status="pending")
    messages = [Message("user", drafter.first_prompt())]
    rounds = settings.repair_rounds
    g5_failures = 0
    try:
        for round_index in range(rounds + 1):
            outcome.rounds = round_index
            state = drafter.draft_round(messages, round_index)
            if state.problems:
                gate, detail = "draft", "; ".join(state.problems)
                outcome.history.append(f"round {round_index}: draft rejected: {detail[:300]}")
                failing, repair_text = ["draft"], drafter.repair_message(
                    "draft", "-", "\n".join(f"- {p}" for p in state.problems), "draft A")
            else:
                checked = state.checked
                patch_b, b_note = drafter.second_reference(state.instruction, checked.contract_file, g5_failures)
                twin = drafter.probes.render_twin(checked.bindings, plan.variant_id)
                source = write_task_source(
                    tasks_root / task_id, task_id=task_id, plan=plan, repo=repo_rel, base_sha=base_sha,
                    checked=checked, instruction=state.instruction, patch_b=patch_b, twin_files=twin,
                    notes=f"Generated by gauntlet generate (seed {plan.seed}, round {round_index}). "
                          f"Draft A: {settings.drafter_model}; {b_note}"
                          f" ({settings.second_drafter_model or settings.drafter_model})."
                          + (" Generator authoring contract v2." if settings.generator_contract_version == 2 else ""))
                outcome.source_dir = source
                say(f"[{task_id}] round {round_index}: validating")
                result = run_validation(source, settings, vcache_root, say, workers)
                outcome.evidence_dir = settings.evidence_dir / task_id
                outcome.counts = result.get("counts", {})
                if result["ship"]:
                    outcome.status, outcome.failing_gates = "shipped", []
                    outcome.history.append(f"round {round_index}: SHIP")
                    return outcome
                failing = result["failing"] or ["G1"]
                gate = failing[0]
                detail = _gate_detail(result, gate)
                outcome.history.append(f"round {round_index}: {', '.join(failing)} failed; {gate}: {detail[:300]}")
                if "G5" in failing:
                    g5_failures += 1
                rep = result.get("repair", {}).get(gate, {})
                others = "".join(f"\n- also failing {g}: {_gate_detail(result, g)[:400]}" for g in failing[1:])
                repair_text = drafter.repair_message(gate, result.get("matrix_md", ""),
                                                     f"{gate}: {detail}\n{rep.get('output', '')}{others}",
                                                     rep.get("implementation", ""))
            outcome.failing_gates = failing
            outcome.gate, outcome.reason = gate, detail
            if round_index == rounds:
                outcome.status = "discarded"
                return outcome
            messages = messages + [Message("assistant", state.response_text), Message("user", repair_text)]
    except PendingLLMCall as pending:
        outcome.status, outcome.pending_key = "pending", pending.key
        outcome.history.append(f"round {outcome.rounds}: waiting for LLM answer {pending.key[:12]}")
    except LLMError as exc:
        # Keep earlier draft/gate evidence when a later provider call fails. It is not a task verdict.
        outcome.status, outcome.reason = "error", str(exc)[:1000]
        outcome.history.append(f"round {outcome.rounds}: provider error: {str(exc)[:300]}")
    return outcome


# --------------------------------------------------------------------------------------------
# The whole run
# --------------------------------------------------------------------------------------------

def generate(repo: Path, sha: str, n: int, seed: int, *, settings: Settings | None = None,
             client: LLMClient | None = None, workers: int = 3, say: Callable[[str], None] | None = None,
             templates: list[str] | None = None) -> GenerateResult:
    """templates: restrict selection to these template ids (e.g. the ones that fit a library naturally)."""
    settings = settings or Settings.from_env()
    say = say or (lambda m: print(m, file=sys.stderr))
    client = client or LLMClient(settings)
    repo = Path(repo).resolve()
    catalogue = load_catalogue(settings.templates_path)
    profile = load_or_analyze(repo, sha, settings, say)
    root = settings.work_dir / "generate" / profile.name
    snapshot = take_snapshot(repo, sha, root / "base", profile.name)
    base_sha = snapshot.sha
    try:
        repo_rel = repo.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        repo_rel = str(repo)

    eligible = set(available_templates())
    if templates:
        eligible &= {t.upper() for t in templates}
    plans, notes = select(profile, catalogue, n, seed, eligible=eligible)
    say(f"selected {len(plans)} task plans for {profile.name} @ {base_sha[:12]} (seed {seed})")
    outcomes = []
    for plan in plans:
        template = catalogue.template(plan.template_id)
        task_id = task_id_for(plan, profile.name)
        get_probe_module(plan.template_id)  # fail early if the library is broken
        drafter = TaskDrafter(client=client, settings=settings, profile=profile, template=template, plan=plan,
                              base=snapshot.path, base_sha=base_sha, work=root / "drafts" / task_id)
        try:
            outcome = run_task(plan, drafter=drafter, repo_rel=repo_rel, base_sha=base_sha, task_id=task_id,
                               settings=settings, tasks_root=root / "tasks",
                               vcache_root=Path(settings.cache_dir).parent / "validations" / profile.name,
                               say=say, workers=workers)
        except LLMError as exc:  # the model API failed after its retries: an infrastructure error, not a verdict
            outcome = TaskOutcome(task_id=task_id, plan=plan, status="error")
            outcome.history.append(f"LLM API error: {str(exc)[:300]}")
        say(f"[{task_id}] {outcome.status.upper()} after {outcome.rounds} repair round(s)")
        outcomes.append(outcome)

    vcache = Path(settings.cache_dir).parent / "validations" / profile.name
    cross_runs, dropped = check_variation(outcomes, settings, vcache, say)
    if client.provider == "outbox":
        stale = client.cache.prune(keep=client.posted, repo=profile.name)
        if stale:
            say(f"removed {len(stale)} stale outbox request(s) no longer asked for")
    result = GenerateResult(repo=repo_rel, base_sha=base_sha, outcomes=outcomes, notes=notes,
                            llm_calls=dict(client.calls), cross_runs=cross_runs)
    publish(result, settings)
    from gauntlet.validator import variation

    data = variation.record_tasks(variation.load_evidence(settings), profile.name, cross_runs, dropped)
    variation.write_evidence(data, settings)
    return result


def check_variation(outcomes: list[TaskOutcome], settings: Settings, vcache: Path,
                    say: Callable[[str], None]) -> tuple[list, list[dict]]:
    """Cross-check every pair of shipped variants of one template in both directions (D53); a pair where neither
    direction fails a test drops the later task. Results are cached like validations."""
    from gauntlet.validator.variation import CrossRun, cross_task

    runs: list[CrossRun] = []
    dropped: list[dict] = []
    by_template: dict[str, list[TaskOutcome]] = {}
    for o in outcomes:
        if o.status == "shipped" and o.source_dir:
            by_template.setdefault(o.plan.template_id, []).append(o)
    for template, group in sorted(by_template.items()):
        kept: list[TaskOutcome] = []
        for candidate in group:
            same = True
            for earlier in kept:
                pair_runs = []
                for x, y in ((earlier, candidate), (candidate, earlier)):
                    pair_runs.append(_cached_cross(x, y, settings, vcache, say, cross_task, CrossRun))
                runs += pair_runs
                if not any(r.divergent for r in pair_runs):  # neither direction fails a test: not variation
                    same = False
                    reason = "; ".join(f"reference of {r.source} passes all F2P+SEC tests of {r.target}"
                                       for r in pair_runs)
                    candidate.status, candidate.gate, candidate.reason = "dropped", "variation", reason
                    candidate.failing_gates = ["variation"]
                    candidate.history.append(f"variation: dropped ({reason})")
                    dropped.append({"task_id": candidate.task_id, "kept": earlier.task_id, "reason": reason})
                    say(f"[{candidate.task_id}] DROPPED: not different enough from {earlier.task_id}")
                    break
            if same:
                kept.append(candidate)
    return runs, dropped


def _cached_cross(x: TaskOutcome, y: TaskOutcome, settings: Settings, vcache: Path, say, cross_task, CrossRun):
    key = hashlib.sha256((_digest_dir(list(x.source_dir.rglob("*")), x.source_dir)
                          + _digest_dir(list(y.source_dir.rglob("*")), y.source_dir)
                          + validator_digest(settings)).encode()).hexdigest()
    path = vcache / "variation" / f"{key}.json"
    if path.is_file():
        say(f"[variation] {x.task_id} -> {y.task_id} cached")
        return CrossRun(**json.loads(path.read_text()))
    say(f"[variation] reference of {x.task_id} against the tests of {y.task_id}")
    run = cross_task(x.source_dir, y.source_dir, settings, settings.work_dir / "variation" / f"{x.task_id}-{y.task_id}")
    path.parent.mkdir(parents=True, exist_ok=True)
    from dataclasses import asdict

    path.write_text(json.dumps(asdict(run), indent=1) + "\n")
    return run


def publish(result: GenerateResult, settings: Settings) -> None:
    """Copy shipped sources to tasks_out/sources, write evidence/discarded.jsonl and the summary."""
    sources = settings.tasks_out / "sources"
    label = settings.run_label or "default"
    shipped_elsewhere = set()  # a task another labelled run shipped keeps its source
    for path in (settings.evidence_dir / "generate" / Path(result.repo).name / "runs").glob("*/summary.json"):
        run = json.loads(path.read_text())
        if run.get("run") != label:
            shipped_elsewhere |= {t["task_id"] for t in run["tasks"] if t["status"] == "shipped"}
    for o in result.outcomes:
        target = sources / o.task_id
        if o.status != "shipped" and o.task_id in shipped_elsewhere:
            continue
        if target.exists():
            shutil.rmtree(target)
        if o.status == "shipped" and o.source_dir:
            shutil.copytree(o.source_dir, target)

    out = settings.evidence_dir / "generate" / Path(result.repo).name
    run_dir = out / "runs" / (settings.run_label or "default")
    run_dir.mkdir(parents=True, exist_ok=True)
    discards = []
    for o in result.outcomes:
        if o.status in ("discarded", "dropped"):
            record = DiscardRecord(task_plan=o.plan,
                                   gate=o.gate if o.gate in GATE_ORDER or o.gate in ("draft", "variation") else "G1",
                                   reason=o.reason[:2000], rounds=o.rounds, task_id=o.task_id, repo=result.repo,
                                   failing_gates=o.failing_gates,
                                   evidence=_display(o.evidence_dir) if o.evidence_dir else "")
            discards.append(record.model_dump_json())
    (run_dir / "discarded.jsonl").write_text("".join(line + "\n" for line in discards))
    (run_dir / "summary.md").write_text(render_summary(result))
    (run_dir / "summary.json").write_text(json.dumps({
        "repo": result.repo, "base_sha": result.base_sha, "run": settings.run_label or "default",
        "generator_contract_version": settings.generator_contract_version,
        "drafters": {"a": settings.drafter_model, "b": settings.second_drafter_model or settings.drafter_model},
        "notes": result.notes, "llm_calls": result.llm_calls,
        "variation": [{**r.__dict__, "divergent": r.divergent} for r in result.cross_runs],
        "tasks": [{"task_id": o.task_id, "template": o.plan.template_id, "variant": o.plan.variant_id,
                   "anchor": f"{o.plan.anchor.file}:{o.plan.anchor.symbol}", "level": o.plan.touchpoint_level,
                   "status": o.status, "rounds": o.rounds, "failing_gates": o.failing_gates,
                   "history": o.history, "counts": o.counts} for o in result.outcomes]}, indent=1) + "\n")
    result.discard_path = combine_runs(settings, result.repo)
    result.summary_path = out / "summary.md"


def combine_runs(settings: Settings, repo: str) -> Path:
    """The repository summary is the union of its labelled runs: per task id a shipped result wins, else the
    latest run's. evidence/discarded.jsonl keeps other repositories and this repository's unshipped discards."""
    out = settings.evidence_dir / "generate" / Path(repo).name
    runs = []
    for path in sorted((out / "runs").glob("*/summary.json"), key=lambda p: p.stat().st_mtime):
        runs.append(json.loads(path.read_text()))
    tasks: dict[str, dict] = {}
    for run in runs:
        for t in run["tasks"]:
            entry = {**t, "run": run.get("run", "default"), "drafters": run.get("drafters", {})}
            if t["task_id"] not in tasks or tasks[t["task_id"]]["status"] != "shipped":
                tasks[t["task_id"]] = entry
    last = runs[-1] if runs else {}
    combined = {"repo": repo, "base_sha": last.get("base_sha", ""), "runs": [r.get("run") for r in runs],
                "notes": last.get("notes", []), "llm_calls": {r.get("run"): r.get("llm_calls") for r in runs},
                "variation": [v for r in runs for v in r.get("variation", [])],
                "tasks": sorted(tasks.values(), key=lambda t: (t["status"] != "shipped", t["task_id"]))}
    (out / "summary.json").write_text(json.dumps(combined, indent=1) + "\n")
    shipped = [t for t in combined["tasks"] if t["status"] == "shipped"]
    lines = [f"# Generation summary: {Path(repo).name} @ {combined['base_sha'][:12]}", "",
             f"{len(shipped)} shipped of {len(combined['tasks'])} task plans across {len(runs)} run(s), "
             f"{len({t['template'] for t in shipped})} templates.", "",
             "| Task | Template | Variant | Level | Status | Rounds | Failing gates | Run (draft A / draft B) |",
             "|---|---|---|---:|---|---:|---|---|"]
    for t in combined["tasks"]:
        d = t.get("drafters", {})
        lines.append(f"| {t['task_id']} | {t['template']} | {t['variant']} | {t['level']} | {t['status']} | "
                     f"{t['rounds']} | {', '.join(t['failing_gates']) or '-'} | {t['run']} "
                     f"({d.get('a', '?')} / {d.get('b', '?')}) |")
    for run in runs:
        lines += ["", f"## Run `{run.get('run')}`", "",
                  f"See `runs/{run.get('run')}/summary.md` (drafters {run.get('drafters')}, LLM calls "
                  f"{run.get('llm_calls')})."]
    (out / "summary.md").write_text("\n".join(lines) + "\n")

    discard_path = settings.evidence_dir / "discarded.jsonl"
    kept = []
    if discard_path.is_file():
        for line in discard_path.read_text().splitlines():
            if line.strip() and json.loads(line).get("repo") != repo:
                kept.append(line)
    shipped_ids = {t["task_id"] for t in shipped}
    for path in sorted((out / "runs").glob("*/discarded.jsonl")):
        for line in path.read_text().splitlines():
            if line.strip() and json.loads(line).get("task_id") not in shipped_ids:
                kept.append(line)
    discard_path.parent.mkdir(parents=True, exist_ok=True)
    discard_path.write_text("".join(line + "\n" for line in kept))
    return discard_path


def _display(path: Path) -> str:
    """Path relative to the Gauntlet root when inside it, else absolute (review finding code-8)."""
    try:
        return str(Path(path).resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(Path(path).resolve())


def render_summary(result: GenerateResult) -> str:
    shipped = result.shipped
    templates = sorted({o.plan.template_id for o in shipped})
    lines = [f"# gauntlet generate: {Path(result.repo).name}", "",
             f"Commit `{result.base_sha[:12]}`. Shipped **{len(shipped)}/{len(result.outcomes)}** tasks across "
             f"**{len(templates)}** templates ({', '.join(templates) or '-'}); "
             f"{sum(o.status == 'discarded' for o in result.outcomes)} discarded, "
             f"{sum(o.status == 'dropped' for o in result.outcomes)} dropped by the variation check, "
             f"{len(result.pending)} pending.", "",
             "| Task | Template | Variant | Anchor | Level | Repairs | Status | F2P/SEC/P2P/Twin | Generic killed "
             "| Security killed | Coverage | Failing gates |",
             "|---|---|---|---|---:|---:|---|---|---|---|---:|---|"]
    for o in result.outcomes:
        c = o.counts or {}
        tests = f"{c.get('f2p', '-')}/{c.get('sec', '-')}/{c.get('p2p', '-')}/{c.get('twin', '-')}" if c else "-"
        gen = f"{c.get('generic_killed')}/{c.get('generic_total')}" if c else "-"
        sec = f"{c.get('security_killed')}/{c.get('security_total')}" if c else "-"
        cov = f"{c['coverage']:.0%}" if c.get("coverage") is not None else "-"
        lines.append(f"| {o.task_id} | {o.plan.template_id} | {o.plan.variant_id} | `{o.plan.anchor.file}` | "
                     f"{o.plan.touchpoint_level} | {o.rounds} | {o.status.upper()} | {tests} | {gen} | {sec} | {cov} | "
                     f"{', '.join(o.failing_gates) or '-'} |")
    lines += ["", "## Per template", "", "| Template | Attempted | Shipped | Variants shipped | Levels shipped |",
              "|---|---:|---:|---|---|"]
    for tid in sorted({o.plan.template_id for o in result.outcomes}):
        group = [o for o in result.outcomes if o.plan.template_id == tid]
        ok = [o for o in group if o.status == "shipped"]
        lines.append(f"| {tid} | {len(group)} | {len(ok)} | {', '.join(o.plan.variant_id for o in ok) or '-'} | "
                     f"{', '.join(str(o.plan.touchpoint_level) for o in ok) or '-'} |")
    if result.cross_runs:
        lines += ["", "## Variation (D53)", "", "| Reference of | Tests of | Status | F2P failed | SEC failed | Divergent |",
                  "|---|---|---|---:|---:|---|"]
        for r in result.cross_runs:
            lines.append(f"| {r.source} | {r.target} | {r.status} | {r.f2p_failed}/{r.f2p_total} | "
                         f"{r.sec_failed}/{r.sec_total} | {'yes' if r.divergent else 'NO'} |")
    lines += ["", "## Rounds", ""]
    for o in result.outcomes:
        lines.append(f"- **{o.task_id}**: " + " / ".join(o.history))
    if result.notes:
        lines += ["", "## Selection notes", ""] + [f"- {n}" for n in result.notes]
    lines += ["", f"LLM calls: {result.llm_calls}"]
    return "\n".join(lines) + "\n"
