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
             workers: Annotated[int, typer.Option("--workers", min=1, help="Parallel container runs.")] = 3) -> None:
    """Draft, validate and repair tasks for a repository (analyze -> match -> draft -> validate -> repair)."""
    from gauntlet.analyzer import AnalyzerError
    from gauntlet.config import Settings
    from gauntlet.drafter.llm import LLMError
    from gauntlet.pipeline import generate as run_generate
    from gauntlet.validator.backends import ValidatorError

    settings = Settings.from_env().model_copy(update={"seed": seed})
    try:
        result = run_generate(repo, sha, n, seed, settings=settings, workers=workers,
                              say=lambda msg: typer.echo(msg, err=True))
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
def package(work: Annotated[Path, typer.Option("--work", help="Validated drafts to package.")] = Path("work"),
            out: Annotated[Path, typer.Option("--out", help="Harbor task output directory.")] = Path("tasks_out")) -> None:
    """Harden validated tasks and write Harbor task directories."""
    _not_yet("package", 6)


@app.command()
def run(tasks: TasksOpt = Path("tasks_out"),
        models: Annotated[str, typer.Option("--models", help="Comma-separated model names.")] = "",
        samples: Annotated[int, typer.Option("--samples", help="Attempts per task and model.", min=1)] = 3) -> None:
    """Evaluate agents on the generated tasks through Harbor."""
    _not_yet("run", 7)


@app.command()
def report(out: Annotated[Path, typer.Option("--out", help="Report directory.")] = Path("evidence/report")) -> None:
    """Compute metrics with Wilson intervals, ablations and charts."""
    _not_yet("report", 7)


@app.command()
def demo() -> None:
    """Run the scripted 5-minute judge demo from cached results."""
    _not_yet("demo", 9)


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
