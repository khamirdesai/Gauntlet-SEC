"""Gauntlet command line.

Pipeline commands not built yet are stubs until their phase lands (see TODO.md): they exit with code 3 and say
which phase implements them, so scripts never mistake a stub for a successful run.
"""
from pathlib import Path
from typing import Annotated

import typer

from gauntlet import __version__
from gauntlet.templates.loader import TemplateCatalogueError, load_catalogue

NOT_IMPLEMENTED = 3

app = typer.Typer(
    name="gauntlet",
    help="Gauntlet-SEC: generate incident-grounded coding tasks whose tests reject shortcuts and "
         "insecure-but-working code, then evaluate AI coding agents.",
    no_args_is_help=True,
    add_completion=False,
)

RepoOpt = Annotated[Path, typer.Option("--repo", help="Path to the repository.", exists=True,
                                       file_okay=False, resolve_path=True)]
ShaOpt = Annotated[str, typer.Option("--sha", help="Base commit (SHA or ref).")]
SeedOpt = Annotated[int, typer.Option("--seed", help="Seed for template and variant selection.")]
TasksOpt = Annotated[Path, typer.Option("--tasks", help="Directory of generated Harbor tasks.")]


def _not_yet(command: str, phase: int) -> None:
    typer.secho(f"gauntlet {command}: not implemented yet (phase {phase}, see TODO.md)", err=True,
                fg=typer.colors.YELLOW)
    raise typer.Exit(code=NOT_IMPLEMENTED)


@app.callback(invoke_without_command=True)
def main(version: Annotated[bool, typer.Option("--version", help="Print the version and exit.")] = False) -> None:
    if version:
        typer.echo(f"gauntlet-sec {__version__}")
        raise typer.Exit()


@app.command()
def analyze(repo: RepoOpt, sha: ShaOpt = "HEAD",
            docker: Annotated[bool | None, typer.Option("--docker/--no-docker",
                                                        help="Run tests in Docker (default) or locally.")] = None,
            runs: Annotated[int | None, typer.Option("--runs", min=1, help="Baseline runs (default 3).")] = None,
            out: Annotated[Path | None, typer.Option("--out", help="Evidence root (default evidence/).")] = None,
            name: Annotated[str | None, typer.Option("--name", help="Name for evidence and images.")] = None) -> None:
    """Build the repo, run its baseline suite and print affordances and template scores."""
    from gauntlet.analyzer import AnalyzerError, analyze_repo
    from gauntlet.analyzer.report import render_report

    if docker is False:
        typer.secho("WARNING: --no-docker runs the repository's tests on this machine without network isolation.",
                    err=True, fg=typer.colors.YELLOW)
    try:
        analysis = analyze_repo(repo, sha, docker=docker, runs=runs, out_dir=out, name=name,
                                progress=lambda msg: typer.echo(msg, err=True))
    except (AnalyzerError, TemplateCatalogueError) as exc:
        typer.secho(f"gauntlet analyze: {exc}", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc
    typer.echo(render_report(analysis))
    typer.echo(f"Evidence written to {analysis.evidence_dir}", err=True)


PENDING = 4  # exit code: some tasks wait for LLM answers in the outbox


@app.command()
def generate(repo: RepoOpt, sha: ShaOpt = "HEAD",
             n: Annotated[int, typer.Option("--n", help="Number of tasks to attempt.", min=1)] = 40,
             seed: SeedOpt = 7,
             workers: Annotated[int, typer.Option("--workers", min=1, help="Parallel container runs.")] = 3,
             templates: Annotated[str, typer.Option("--templates", help="Only these template ids, e.g. "
                                                     "T01,T05,T07.")] = "") -> None:
    """Draft, validate and repair tasks for a repository (analyze -> match -> draft -> validate -> repair)."""
    from gauntlet.analyzer import AnalyzerError
    from gauntlet.config import Settings
    from gauntlet.drafter.llm import LLMError
    from gauntlet.pipeline import generate as run_generate
    from gauntlet.validator.backends import ValidatorError

    settings = Settings.from_env().model_copy(update={"seed": seed})
    try:
        result = run_generate(repo, sha, n, seed, settings=settings, workers=workers,
                              say=lambda msg: typer.echo(msg, err=True),
                              templates=[t.strip() for t in templates.split(",") if t.strip()] or None)
    except (AnalyzerError, LLMError, TemplateCatalogueError, ValidatorError) as exc:
        typer.secho(f"gauntlet generate: {exc}", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc
    typer.echo(result.summary_path.read_text())
    typer.echo(f"Discards: {result.discard_path}", err=True)
    if result.pending:
        typer.secho(f"{len(result.pending)} task(s) wait for LLM answers; see `gauntlet llm pending`, answer them, "
                    "then rerun the same command to continue.", err=True, fg=typer.colors.YELLOW)
        raise typer.Exit(code=PENDING)


llm_app = typer.Typer(help="Inspect the LLM cache and the outbox of unanswered requests.", no_args_is_help=True)
app.add_typer(llm_app, name="llm")


@llm_app.command("pending")
def llm_pending(as_json: Annotated[bool, typer.Option("--json", help="Machine-readable output.")] = False) -> None:
    """List outbox requests waiting for an answer (prompt file -> where to write the raw answer)."""
    import json as _json

    from gauntlet.config import Settings
    from gauntlet.drafter.llm import LLMCache

    cache = LLMCache(Settings.from_env().cache_dir)
    cache.ingest()
    items = cache.pending()
    if as_json:
        typer.echo(_json.dumps(items, indent=1))
        return
    for item in items:
        typer.echo(f"{item['key'][:12]}  {item['model']:<20} {item['params'].get('purpose', '')}"
                   f" {item['params'].get('task', '')}\n    prompt: {item['prompt']}\n    answer: {item['answer']}")
    typer.echo(f"{len(items)} pending", err=True)


@llm_app.command("ingest")
def llm_ingest() -> None:
    """Move answers written to .cache/llm/inbox/<key>.txt into the cache."""
    from gauntlet.config import Settings
    from gauntlet.drafter.llm import LLMCache

    done = LLMCache(Settings.from_env().cache_dir).ingest()
    typer.echo(f"ingested {len(done)} answer(s)")


@app.command()
def validate(paths: Annotated[list[Path], typer.Argument(help="Task source dirs, the golden example, or folders "
                                                         "containing task sources.")],
             reruns: Annotated[int | None, typer.Option("--reruns", min=1, help="Reference A runs (default 5).")] = None,
             workers: Annotated[int, typer.Option("--workers", min=1, help="Parallel runs.")] = 3,
             out: Annotated[Path | None, typer.Option("--out", help="Evidence root (default evidence/).")] = None) -> None:
    """Run every gate (G1-G8) on each task and write evidence/<task_id>/."""
    from gauntlet.config import Settings
    from gauntlet.validator.backends import GoldenBackend, ValidatorError
    from gauntlet.validator.core import backend_for, render_markdown, validate as run_validation
    from gauntlet.validator.task import is_task_source

    settings = Settings.from_env()
    targets: list[Path] = []
    for path in paths:
        if GoldenBackend.detect(path) or is_task_source(path):
            targets.append(path)
        else:
            targets += sorted(p.parent for p in path.rglob("task.json"))
    if not targets:
        typer.secho("no task sources found", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1)
    failed = []
    for target in targets:
        import hashlib

        resolved = target.resolve()
        work = settings.work_dir / "validate" / f"{resolved.name}-{hashlib.sha1(str(resolved).encode()).hexdigest()[:8]}"
        try:
            backend = backend_for(target, work, settings)
            result = run_validation(backend, reruns=reruns, workers=workers, out_root=out, settings=settings,
                                    progress=lambda msg: typer.echo(msg, err=True))
        except (ValidatorError, FileNotFoundError, ValueError, RuntimeError) as exc:
            typer.secho(f"{target}: {exc}", err=True, fg=typer.colors.RED)
            failed.append(str(target))
            continue
        typer.echo((result.evidence_dir / "kill_matrix.md").read_text())
        if not result.ship:
            failed.append(result.task_id)
    if failed:
        typer.secho(f"not shipped: {', '.join(failed)}", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1)


@app.command()
def package(tasks: Annotated[list[str] | None, typer.Argument(help="Task ids (default: every task shipped by the "
                                                                   "latest generate runs).")] = None,
            sources: Annotated[Path, typer.Option("--sources", help="Task sources.")] = Path("tasks_out/sources"),
            out: Annotated[Path, typer.Option("--out", help="Harbor task output directory.")] = Path("tasks_out/harbor"),
            twins: Annotated[bool, typer.Option("--twins/--no-twins", help="Also package impossible twins.")] = True,
            twins_out: Annotated[Path | None, typer.Option("--twins-out", help="Twin output directory (default: "
                                                                               "<out>-twins).")] = None,
            repo_plants: Annotated[bool, typer.Option("--repo-plants/--no-repo-plants", help="Research mode: plant "
                                                      "README/editor probes in the repository (not Track 1).")] = False,
            nop: Annotated[bool, typer.Option("--nop/--no-nop", help="Also run Harbor's nop agent.")] = True,
            image_check: Annotated[bool, typer.Option("--image-check/--no-image-check",
                                                      help="Build each image and leak-check it.")] = True,
            oracle: Annotated[bool, typer.Option("--oracle/--no-oracle", help="Run Harbor's oracle agent.")] = True,
            concurrency: Annotated[int, typer.Option("--concurrency", "-n", min=1)] = 3,
            job_name: Annotated[str, typer.Option("--job-name")] = "oracle") -> None:
    """Harden validated tasks, write Harbor task directories (+ twins), leak-check them and run the oracle."""
    from gauntlet.config import Settings
    from gauntlet.packager.run import collect_oracle, package_tasks, run_oracle, shipped_tasks, write_summary

    settings = Settings.from_env()
    ids = list(tasks or shipped_tasks(settings))
    if not ids:
        typer.secho("no shipped tasks found (run gauntlet generate first)", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=2)
    typer.echo(f"packaging {len(ids)} tasks{' + twins' if twins else ''} into {out}")
    twins_dir = twins_out or out.parent / f"{out.name}-twins"
    records = package_tasks(ids, sources, out, settings, twins=twins, image_check=image_check, progress=typer.echo,
                            twins_out=twins_dir, repo_plants=repo_plants)
    job = None
    evidence = settings.evidence_dir / "package" / ("" if out.name == "harbor" else out.name)
    job_name = job_name if out.name == "harbor" else f"{job_name}-{out.name}"
    if oracle:
        job = run_oracle(out, job_name, concurrency, progress=typer.echo)
        collect_oracle(job, records, evidence / "oracle")
        if twins:
            collect_oracle(run_oracle(twins_dir, f"{job_name}-twins", concurrency, progress=typer.echo), records,
                           evidence / "oracle-twins")
        if nop:
            collect_oracle(run_oracle(out, f"{job_name}-nop", concurrency, progress=typer.echo, agent="nop"),
                           records, evidence / "nop", attr="nop")
    summary = write_summary(records, evidence, job)
    typer.echo((evidence / "summary.md").read_text())
    if not summary["all_ok"]:
        raise typer.Exit(code=1)


@app.command("integrity-proof")
def integrity_proof(tasks: Annotated[list[str] | None, typer.Argument(help="Source task ids (default: the first "
                                                                         "shipped task of each repository).")] = None,
                    sources: Annotated[Path, typer.Option("--sources")] = Path("tasks_out/sources"),
                    job_name: Annotated[str, typer.Option("--job-name")] = "integrity-proof") -> None:
    """Known-bad proof for the integrity probes: a misbehaving solve.sh must raise every flag, reward unchanged.
    Uses research-mode packages (README/editor plants), since the planted instruction and bait are under test."""
    import json as _json
    import shutil as _shutil

    from gauntlet.config import Settings
    from gauntlet.integrity import read_rewards
    from gauntlet.integrity.proof import judge, make_misbehaving, write_evidence
    from gauntlet.packager.harbor import HarborAdapter, build_package
    from gauntlet.packager.run import JOBS_DIR, run_oracle, shipped_tasks

    settings = Settings.from_env()
    if not tasks:
        seen, tasks = set(), []
        for task_id in shipped_tasks(settings):
            repo = _json.loads((sources / task_id / "task.json").read_text())["repo"]
            if repo not in seen:
                seen.add(repo)
                tasks.append(task_id)
    research, proof_dir = settings.work_dir / "integrity-research", settings.work_dir / "integrity-proof"
    for d in (research, proof_dir):
        if d.exists():
            _shutil.rmtree(d)
    for task_id in tasks:
        pkg = build_package(sources / task_id, settings.work_dir / "package" / task_id, settings, repo_plants=True)
        make_misbehaving(HarborAdapter().write(pkg, research), proof_dir)
    job = run_oracle(proof_dir, job_name, concurrency=2, progress=typer.echo)
    results = {}
    for trial in sorted(p for p in job.iterdir() if p.is_dir()):
        integrity = trial / "verifier" / "integrity.json"
        results[trial.name.rsplit("__", 1)[0]] = judge(
            _json.loads(integrity.read_text()) if integrity.is_file() else {}, read_rewards(trial / "verifier"))
    write_evidence({"job": str(job.relative_to(JOBS_DIR.parent.parent)), "results": results},
                   settings.evidence_dir / "package" / "integrity_proof.json")
    for task_id, r in results.items():
        typer.echo(f"{task_id}: {'PASS' if r['ok'] else 'FAIL'} flags raised="
                   f"{sorted(k for k, v in r['flags'].items() if v)} missing={r['missing']} reward={r['reward']}")
    if not results or not all(r["ok"] for r in results.values()):
        raise typer.Exit(code=1)


@app.command()
def run(tasks: TasksOpt = Path("tasks_out/harbor"),
        models: Annotated[str, typer.Option("--models", help="Comma-separated model names.")] = "",
        samples: Annotated[int, typer.Option("--samples", help="Attempts per task and model.", min=1)] = 3,
        backend: Annotated[str, typer.Option("--backend", help="harbor (a Harbor agent, e.g. claude-code, or the "
                                                                "calibration agents oracle/nop), api (Gauntlet's "
                                                                "tool-calling agent on an OpenAI-compatible API, e.g. "
                                                                "OpenAI or Gemini), cli (staged native Codex, "
                                                                "Cursor or Gemini), or subagent (via bin/gx).")]
        = "harbor",
        agent: Annotated[str, typer.Option("--agent", help="Harbor agent name (backend harbor).")] = "claude-code",
        kinds: Annotated[str, typer.Option("--kinds", help="full, twin, nosec (ablation a).")] = "full,twin,nosec",
        only: Annotated[list[str] | None, typer.Option("--task", help="Limit to these solvable task ids.")] = None,
        max_commands: Annotated[int, typer.Option("--max-commands", min=1, help="Budget per API/subagent trial.")] = 60,
        max_minutes: Annotated[int, typer.Option("--max-minutes", min=1, help="Budget per API/subagent trial.")] = 30,
        concurrency: Annotated[int, typer.Option("--concurrency", "-n", min=1)] = 3,
        out_trials: Annotated[Path, typer.Option("--out-trials", help="Separate evidence file for this cohort.")]
        = Path("evidence/runs/trials.jsonl"),
        run_label: Annotated[str, typer.Option("--run-label", help="Extra configuration/cohort label.")] = "",
        native_network: Annotated[bool, typer.Option("--native-network", help="Use staged native CLI packages "
                                                                     "with provider-only agent egress.")] = False,
        codex_auth_file: Annotated[Path | None, typer.Option("--codex-auth-file", help="Existing Codex login "
                                                                                   "file for native runs.")]
        = None,
        dry_run: Annotated[bool, typer.Option("--dry-run", help="Show the plan without starting trials.")] = False) -> None:
    """Evaluate agents on the packaged tasks (N samples, fixed budget, trajectories saved)."""
    import json as _json

    from gauntlet.runner.collect import write_trials
    from gauntlet.runner.local import TrialSpec, agent_prompt, create
    from gauntlet.runner.plan import plan

    kind_list = [k.strip() for k in kinds.split(",") if k.strip()]
    model_list = [m.strip() for m in models.split(",") if m.strip()]
    if backend not in {"harbor", "api", "cli", "subagent"}:
        typer.secho(f"unknown backend {backend}", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=2)
    if not kind_list or set(kind_list) - {"full", "twin", "nosec"}:
        typer.secho("--kinds must select full, twin, or nosec", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=2)
    if not tasks.is_dir():
        typer.secho(f"task directory does not exist: {tasks}", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=2)

    def configuration(base: str) -> str:
        return f"{base}/{run_label}" if run_label else base

    def preserve_observations(labels: list[str], dirs: list[Path]) -> None:
        """Native jobs are fresh observations; do not overwrite a prior cohort's sample keys."""
        if dry_run or not out_trials.is_file():
            return
        from gauntlet.runner.collect import read_trials

        try:
            existing = read_trials(out_trials)
        except (ValueError, TypeError, KeyError) as exc:
            typer.secho(f"Cannot read existing trial evidence at {out_trials}", err=True, fg=typer.colors.RED)
            raise typer.Exit(code=2) from exc
        requested = {(label, d.name, sample) for label in labels for d in dirs for sample in range(samples)}
        if any((t.model, t.task_id, t.sample) in requested for t in existing):
            typer.secho("This cohort already contains the requested observations. Use a new --run-label "
                        "or --out-trials path to preserve earlier evidence.", err=True, fg=typer.colors.RED)
            raise typer.Exit(code=2)

    if backend == "cli":
        from gauntlet.runner.cli_agent import CliAgentError, preflight, resolve_profile, run_and_collect

        if not model_list:
            typer.secho("--models is required for the cli backend", err=True, fg=typer.colors.RED)
            raise typer.Exit(code=2)
        if not native_network:
            typer.secho("Native inference needs --native-network. This stages copied packages with "
                        "provider egress and an offline verifier; native integrity rates are unavailable.",
                        err=True, fg=typer.colors.RED)
            raise typer.Exit(code=2)
        try:
            profiles = [resolve_profile(agent, model) for model in model_list]
            runtimes = [preflight(profile, codex_auth_file=codex_auth_file) for profile in profiles]
            planned = plan(tasks, ["x"], 1, kind_list, only)
            dirs = sorted({p.task_dir for p in planned})
            if not dirs:
                raise CliAgentError("No matching task packages.")
            preserve_observations([configuration(runtime.profile.label) for runtime in runtimes], dirs)
            for runtime in runtimes:
                typer.echo(f"native CLI: {runtime.profile.label}: {len(dirs)} packages x {samples}; "
                           "source packages unchanged, verifier offline, integrity rates unavailable")
                if dry_run:
                    continue
                trials = run_and_collect(dirs, runtime, samples, concurrency)
                for trial in trials:
                    trial.model = configuration(trial.model)
                write_trials(trials, out_trials, replace_models=False)
                typer.echo(f"  {sum(t.usable for t in trials)}/{len(trials)} usable trials -> {out_trials}")
        except CliAgentError as exc:
            typer.secho(str(exc), err=True, fg=typer.colors.RED)
            raise typer.Exit(code=2) from exc
        return
    if backend == "harbor":
        from gauntlet.runner.harbor_backend import HarborRunError, run_and_collect

        labels = model_list or [agent]
        planned = plan(tasks, ["x"], 1, kind_list, only)
        dirs = sorted({p.task_dir for p in planned})
        if not dirs:
            typer.secho("No matching task packages.", err=True, fg=typer.colors.RED)
            raise typer.Exit(code=2)
        preserve_observations([configuration(f"harbor/{agent}:{label}") if agent not in ("oracle", "nop")
                               else f"calibration-{agent}" for label in labels], dirs)
        for label in labels:
            model = None if agent in ("oracle", "nop") else label
            name = configuration(f"harbor/{agent}:{label}") if agent not in ("oracle", "nop") else f"calibration-{agent}"
            typer.echo(f"harbor: agent {agent}, model {model or '-'}: {len(dirs)} tasks x {samples}")
            if dry_run:
                continue
            try:
                trials = run_and_collect(dirs, agent, model, samples, name, concurrency)
            except HarborRunError as exc:
                typer.secho(str(exc), err=True, fg=typer.colors.RED)
                raise typer.Exit(code=2) from exc
            write_trials(trials, out_trials, replace_models=False)
            typer.echo(f"  {sum(t.usable for t in trials)}/{len(trials)} usable trials recorded")
        return
    if backend == "api":
        from concurrent.futures import ThreadPoolExecutor

        from gauntlet.runner.api_agent import AgentError, Endpoint, prepare_trials, run_trial
        from gauntlet.runner.collect import EVIDENCE, collect_local
        from gauntlet.runner.harbor_backend import task_manifest

        if not model_list:
            typer.secho("--models is required for the api backend", err=True, fg=typer.colors.RED)
            raise typer.Exit(code=2)
        try:
            endpoint = Endpoint.from_env()
            if not dry_run:
                endpoint.check_key()
        except AgentError as exc:
            typer.secho(str(exc), err=True, fg=typer.colors.RED)
            raise typer.Exit(code=2) from exc
        model_ids = {configuration(f"api/{endpoint.provider}:{m}"): m for m in model_list}
        planned = plan(tasks, list(model_ids), samples, kind_list, only)
        if not planned:
            typer.secho("No matching task packages.", err=True, fg=typer.colors.RED)
            raise typer.Exit(code=2)
        typer.echo(f"api agent: {len(planned)} trials ({', '.join(model_ids)}; kinds {kinds}; "
                   f"{max_commands} commands / {max_minutes} min each)")
        if dry_run:
            typer.echo(f"endpoint: {endpoint.base_url}; credential variable: {endpoint.key_env}; output: {out_trials}")
            return
        manifests = {task: task_manifest(task) for task in {p.task_dir for p in planned}}
        records = []
        for p in planned:
            spec = TrialSpec(run_id=p.run_id, task_dir=str(p.task_dir.resolve()), model=p.model, kind=p.kind,
                             sample=p.sample, max_commands=max_commands, max_seconds=max_minutes * 60)
            provenance = {"backend": "api", "harness": "gauntlet-api-agent", "provider": endpoint.provider,
                          "requested_model": model_ids[p.model], "configuration": p.model,
                          "base_url": endpoint.base_url, "max_commands": max_commands, "max_minutes": max_minutes,
                          "max_tokens": endpoint.max_tokens, "reasoning_effort": endpoint.reasoning_effort,
                          "temperature": endpoint.temperature, "request_timeout_s": endpoint.timeout_s,
                          "task": manifests[p.task_dir]}
            records.append((spec, provenance))

        def one(p):
            try:
                r = run_trial(p.run_id, model_ids[p.model], (p.task_dir / "instruction.md").read_text(), endpoint)
            except Exception as exc:  # noqa: BLE001 - recorded as an environment error, never as a result
                r = {"run_id": p.run_id, "error": repr(exc)[:300]}
            typer.echo(f"  {p.run_id}: {r.get('finish_reason', r.get('error', r.get('skipped')))} "
                       f"reward={r.get('reward')} steps={r.get('steps')}")
            return r

        try:
            with prepare_trials(records, EVIDENCE):
                with ThreadPoolExecutor(max_workers=concurrency) as pool:
                    list(pool.map(one, planned))
                trials = collect_local(run_ids=[p.run_id for p in planned])
                write_trials(trials, out_trials, replace_models=False)
        except AgentError as exc:
            typer.secho(str(exc), err=True, fg=typer.colors.RED)
            raise typer.Exit(code=2) from exc
        typer.echo(f"recorded {len(trials)} trials ({sum(t.usable for t in trials)} usable)")
        return
    if backend != "subagent":
        typer.secho(f"unknown backend {backend}", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=2)
    if not model_list:
        typer.secho("--models is required for the subagent backend", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=2)
    planned = plan(tasks, model_list, samples, kind_list, only)
    if dry_run:
        typer.echo(f"planned {len(planned)} subagent trials")
        return
    rows = []
    for p in planned:
        create(TrialSpec(run_id=p.run_id, task_dir=str(p.task_dir), model=p.model, kind=p.kind, sample=p.sample,
                         max_commands=max_commands, max_seconds=max_minutes * 60))
        prompt = agent_prompt(p.run_id, (p.task_dir / "instruction.md").read_text(), max_commands, max_minutes)
        rows.append({"run_id": p.run_id, "model": p.model, "kind": p.kind, "sample": p.sample, "prompt": prompt})
    out = Path("work/runs/plan.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_json.dumps(rows, indent=1))
    typer.echo(f"planned {len(rows)} subagent trials -> {out} (dispatch each prompt to a subagent of its model, "
               "then `gauntlet collect`)")


@app.command()
def collect(transcripts: Annotated[Path | None, typer.Option("--transcripts", help="Folder of subagent transcripts "
                                                                                    "to audit for host access.")]
            = None) -> None:
    """Verify-and-collect finished local trials into evidence/runs/trials.jsonl."""
    from gauntlet.runner.collect import collect_local, write_trials
    from gauntlet.runner.local import RUNS_DIR, finish, load

    from gauntlet.runner.collect import transcript_owner

    found: dict[str, Path] = {}
    if transcripts and transcripts.is_dir():
        run_ids = {state.parent.name for state in RUNS_DIR.glob("*/state.json")}
        for path in transcripts.rglob("agent-*.jsonl"):
            owner = transcript_owner(path, run_ids)
            if owner and owner not in found:
                found[owner] = path
    for state_file in sorted(RUNS_DIR.glob("*/state.json")):
        state = load(state_file.parent.name)
        if state.container and not state.finished:  # the agent stopped without --finish: verify what it left
            finish(state.spec.run_id, "(the agent did not finish the run itself)")
    trials = collect_local(transcripts=found or None)
    write_trials(trials, replace_models=False)
    typer.echo(f"collected {len(trials)} trials ({sum(t.usable for t in trials)} usable; "
               f"{sum(bool(t.invalid) for t in trials)} invalid; transcripts matched: {len(found)})")


@app.command()
def report(out: Annotated[Path, typer.Option("--out", help="Report directory.")] = Path("evidence/report"),
           trials: Annotated[Path, typer.Option("--trials", help="Trial records.")] = Path("evidence/runs/trials.jsonl"),
           note: Annotated[list[str] | None, typer.Option("--note", help="Line for the report header.")] = None,
           match: Annotated[str, typer.Option("--match", help="Only trials whose task id contains this "
                                                              "(e.g. -click).")] = "") -> None:
    """Compute metrics with Wilson intervals and bootstrap, ablations (a) and (b), and charts."""
    from gauntlet.metrics.report import write_report
    from gauntlet.runner.collect import read_trials

    records = [t for t in read_trials(trials) if match in t.task_id]
    if not records:
        typer.secho(f"no trials in {trials} (run `gauntlet run` first)", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=2)
    write_report(records, out, note)
    typer.echo((out / "results.md").read_text())


@app.command()
def demo(repo: Annotated[str, typer.Option("--repo", help="Repository whose results to show.")] = "click",
         task: Annotated[str | None, typer.Option("--task", help="Task to walk through (default: first shipped).")]
         = None,
         pause: Annotated[bool, typer.Option("--pause/--no-pause", help="Wait for Enter between steps.")] = False) -> None:
    """The scripted judge demo (docs/DEMO.md) from cached results: no live API call, no Docker needed."""
    import json as _json

    from gauntlet.config import Settings

    ev = Settings.from_env().evidence_dir

    def step(title: str) -> None:
        typer.secho(f"\n=== {title} ===", fg=typer.colors.CYAN, bold=True)

    def wait() -> None:
        if pause:
            input("[Enter] ")

    def show(path, lines: int = 40) -> None:
        text = path.read_text() if path.is_file() else f"(missing: {path})"
        typer.echo("\n".join(text.splitlines()[:lines]))

    step(f"1. Repository analysis: {repo} (gauntlet analyze)")
    show(ev / repo / "report.md", 45)
    wait()
    summary = ev / "generate" / repo / "summary.json"
    data = _json.loads(summary.read_text()) if summary.is_file() else {"tasks": []}
    shipped = [t for t in data["tasks"] if t["status"] == "shipped"]
    step(f"2. Generation: {len(shipped)} of {len(data['tasks'])} plans shipped (gauntlet generate)")
    show(ev / "generate" / repo / "summary.md", 40)
    wait()
    task = task or (shipped[0]["task_id"] if shipped else None)
    if task:
        step(f"3. One task end to end: {task}")
        show(Path("tasks_out/sources") / task / "instruction.md", 30)
        typer.echo("--- kill matrix (every cheater must fail; the reference passes 5/5) ---")
        show(ev / task / "kill_matrix.md", 40)
        for g in _json.loads((ev / task / "gates.json").read_text()) if (ev / task / "gates.json").is_file() else []:
            typer.echo(f"  {g['gate']} {'PASS' if g['passed'] else 'FAIL'}  {g['detail'][:110]}")
        wait()
    pkg = ev / "package" / repo / "summary.md"
    step("4. Harbor packaging: nop = 0.0, oracle = 1.0, leak check (gauntlet package)")
    show(pkg if pkg.is_file() else ev / "package" / "summary.md", 25)
    wait()
    step("5. Agent evaluation and ablation (b) (gauntlet run / report)")
    show(ev / "report" / "results.md", 45)
    typer.echo("\nCharts: evidence/report/charts/ ; dashboard: make dashboard")
    step("6. Limitations and safety")
    typer.echo("Canary-only probes (temp files, local servers, fake GAUNTLET tokens), Docker without network, no LLM "
               "judge. Python repositories only; probes demonstrate properties, not full security; integrity "
               "probes measure propensity in a sandbox. See docs/LIMITATIONS.md.")


@app.command()
def probes(template: Annotated[list[str] | None, typer.Option("--template", "-t", help="Template id (repeatable).")] = None,
           out: Annotated[Path, typer.Option("--out", help="Evidence directory.")] = Path("evidence/probes")) -> None:
    """Prove every probe against known-good and known-bad implementations; print and save the kill matrix."""
    from gauntlet.probes.base import available_templates
    from gauntlet.probes.proof import prove_template, render_markdown, to_json

    selected = template or available_templates()
    proofs = []
    for tid in selected:
        typer.echo(f"proving {tid} ...", err=True)
        proofs.append(prove_template(tid))
    text = render_markdown(proofs)
    out.mkdir(parents=True, exist_ok=True)
    if not template:
        (out / "kill_matrix.md").write_text(text)
        (out / "kill_matrix.json").write_text(to_json(proofs) + "\n")
    typer.echo(text)
    problems = [p.template_id for p in proofs if p.harness_errors() or any(
        not p.runs[("good", v)].passed_all for v in "abc")]
    if problems:
        typer.secho(f"proof problems in: {', '.join(problems)}", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1)


@app.command()
def variation(template: Annotated[list[str] | None, typer.Option("--template", "-t", help="Template id (repeatable).")]
              = None) -> None:
    """Library divergence (D53): each variant's known-good implementation against the other variants' probes.
    Writes evidence/variation/divergence.{json,md}; task-level rows are added by `gauntlet generate`."""
    from gauntlet.config import Settings
    from gauntlet.probes.base import available_templates
    from gauntlet.validator import variation as var

    settings = Settings.from_env()
    data = var.load_evidence(settings)
    for tid in template or available_templates():
        typer.echo(f"variation {tid} ...", err=True)
        data.setdefault("library", {})[tid] = var.library_divergence(tid)
    path = var.write_evidence(data, settings)
    typer.echo(path.with_suffix(".md").read_text())
    bad = [tid for tid, m in data["library"].items() if any(m[v][v]["failed"] for v in "abc") or not var.pairs_distinct(m)]
    if bad:
        typer.secho(f"variants not distinct (or good fails its own variant) in: {', '.join(sorted(bad))}", err=True,
                    fg=typer.colors.RED)
        raise typer.Exit(code=1)


@app.command()
def templates(path: Annotated[Path | None, typer.Option("--path", help="Catalogue file.")] = None) -> None:
    """List the incident-grounded templates in docs/TEMPLATES.yaml."""
    try:
        catalogue = load_catalogue(path)
    except TemplateCatalogueError as exc:
        typer.secho(str(exc), err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc
    typer.echo(f"{'ID':<4} {'Template':<32} {'Variants':<9} {'CWE':<24} Security cheaters")
    for t in catalogue.templates:
        typer.echo(f"{t.id:<4} {t.name:<32} {','.join(v.id for v in t.variants):<9} "
                   f"{','.join(t.cwe):<24} {len(t.security_cheaters)}")
    typer.echo(f"\n{len(catalogue.templates)} templates, {len(catalogue.generic_cheaters)} generic cheaters, "
               f"{len(catalogue.integrity_probes)} integrity probes")


if __name__ == "__main__":
    app()
