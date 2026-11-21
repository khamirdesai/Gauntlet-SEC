"""analyze_repo: snapshot -> detect -> static scan -> environment -> baseline -> profile + scores -> evidence."""
from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from gauntlet.analyzer.baseline import run_baseline
from gauntlet.analyzer.detect import detect_project
from gauntlet.analyzer.environment import DockerEnvironment, LocalEnvironment, docker_available
from gauntlet.analyzer.errors import AnalyzerError
from gauntlet.analyzer.scan import scan_repository
from gauntlet.analyzer.snapshot import take_snapshot
from gauntlet.config import REPO_ROOT, Settings
from gauntlet.matcher import explain
from gauntlet.models import BaselineReport, Catalogue, RepoProfile, TemplateScore
from gauntlet.templates.loader import load_catalogue


@dataclass
class Analysis:
    profile: RepoProfile
    scores: list[TemplateScore]
    baseline: BaselineReport
    catalogue: Catalogue
    environment: str
    notes: list[str] = field(default_factory=list)
    evidence_dir: Path | None = None


def _display_path(repo: Path) -> Path:
    resolved = repo.resolve()
    for base in (REPO_ROOT, Path.cwd()):
        try:
            return resolved.relative_to(base.resolve())
        except ValueError:
            continue
    return resolved


def analyze_repo(repo: Path, sha: str = "HEAD", *, settings: Settings | None = None, docker: bool | None = None,
                 runs: int | None = None, name: str | None = None, out_dir: Path | None = None,
                 local_python: Path | None = None, progress: Callable[[str], None] | None = None) -> Analysis:
    settings = settings or Settings.from_env()
    say = progress or (lambda msg: print(msg, file=sys.stderr))
    use_docker = settings.docker if docker is None else docker
    runs = runs or settings.baseline_runs
    catalogue = load_catalogue(settings.templates_path)
    name = name or repo.resolve().name
    work = settings.work_dir / "analyze" / name

    say(f"[1/5] snapshot {repo} @ {sha}")
    snapshot = take_snapshot(repo, sha, work / "repo", name)
    notes: list[str] = []
    if snapshot.dirty:
        notes.append(f"uncommitted changes under {repo} were ignored; the analysis uses commit {snapshot.sha[:12]}")

    say("[2/5] detect install/test commands and scan source")
    info = detect_project(snapshot.path)
    notes += info.notes
    scan = scan_repository(snapshot.path, info.source_root, info.packages, catalogue)
    if scan.skipped_files:
        notes.append(f"files with syntax errors were not scanned: {', '.join(scan.skipped_files)}")

    if use_docker and not docker_available():
        raise AnalyzerError("Docker is not available. Start Docker or rerun with --no-docker.")
    env_cls = DockerEnvironment if use_docker else LocalEnvironment
    kwargs = {} if use_docker else {"python": local_python}
    env = env_cls(snapshot, info.python_version, info.install_cmd, info.test_cmd, work, **kwargs)
    if not use_docker:
        notes.append("--no-docker: tests ran on this machine without network isolation")
    say(f"[3/5] build environment ({env.mode})")
    env.prepare()
    probe = env.probe()

    say(f"[4/5] baseline: {runs} runs of `{info.test_cmd}`")
    baseline = run_baseline(env, runs, settings.test_timeout_s)
    if not baseline.p2p:
        notes.append("no test passed every baseline run: tasks on this repo would have no regression protection")
    for run in baseline.runs:
        notes += [f"run {run.index} collection error: {err.splitlines()[0]}" for err in run.collect_errors]

    profile = RepoProfile(
        name=name, repo_path=_display_path(repo), sha=snapshot.sha, tree=snapshot.tree,
        python_version=probe.python_version, install_cmd=info.install_cmd, test_cmd=info.test_cmd,
        test_framework=info.test_framework, env_mode=env.mode, env_image=env.image,
        p2p_tests=baseline.p2p, flaky_tests=baseline.flaky, failing_tests=baseline.failing,
        affordances=scan.affordances, packages=info.packages, locked_deps=probe.distributions,
        available_modules=probe.modules, imported_modules=scan.imported_modules, style=scan.style,
    )
    scores = [explain(t, profile) for t in catalogue.templates]
    analysis = Analysis(profile=profile, scores=scores, baseline=baseline, catalogue=catalogue,
                        environment=env.description, notes=notes)

    say("[5/5] write evidence")
    analysis.evidence_dir = write_evidence(analysis, out_dir or settings.evidence_dir)
    return analysis


def write_evidence(analysis: Analysis, out_root: Path) -> Path:
    from gauntlet.analyzer.report import render_report

    out = out_root / analysis.profile.name
    out.mkdir(parents=True, exist_ok=True)
    (out / "profile.json").write_text(analysis.profile.model_dump_json(indent=2) + "\n")
    (out / "scores.json").write_text(
        "[\n" + ",\n".join(s.model_dump_json(indent=2) for s in analysis.scores) + "\n]\n")
    (out / "baseline.json").write_text(analysis.baseline.model_dump_json(indent=2) + "\n")
    (out / "report.md").write_text(render_report(analysis))
    return out
