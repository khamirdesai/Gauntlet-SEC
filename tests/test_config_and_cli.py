"""Settings come from GAUNTLET_* environment variables; CLI stubs never pretend to succeed."""
import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from gauntlet.cli import NOT_IMPLEMENTED, app
from gauntlet.config import REPO_ROOT, Settings

runner = CliRunner()


def test_settings_defaults():
    s = Settings.from_env({})
    assert s.seed == 7 and s.reference_reruns == 5 and s.coverage_min == 0.8 and s.docker is True
    assert s.templates_path == REPO_ROOT / "docs" / "TEMPLATES.yaml"


def test_settings_env_overrides():
    s = Settings.from_env({"GAUNTLET_SEED": "11", "GAUNTLET_DOCKER": "false", "GAUNTLET_COVERAGE_MIN": "0.9",
                           "UNRELATED": "x"})
    assert (s.seed, s.docker, s.coverage_min) == (11, False, 0.9)


def test_settings_reject_bad_values():
    with pytest.raises(ValidationError):
        Settings.from_env({"GAUNTLET_COVERAGE_MIN": "1.5"})


def test_help_lists_every_command():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for command in ("analyze", "generate", "validate", "package", "run", "report", "demo", "templates"):
        assert command in result.output


def test_templates_command_lists_catalogue():
    result = runner.invoke(app, ["templates"])
    assert result.exit_code == 0, result.output
    assert "T04  Safe archive import/export" in result.output
    assert "12 templates, 6 generic cheaters, 7 integrity probes" in result.output


def test_templates_command_reports_bad_catalogue(tmp_path):
    bad = tmp_path / "t.yaml"
    bad.write_text("- not a mapping\n")
    result = runner.invoke(app, ["templates", "--path", str(bad)])
    assert result.exit_code == 1


def test_demo_runs_from_evidence_without_docker():
    result = runner.invoke(app, ["demo", "--repo", "notes_web", "--no-pause"])
    assert result.exit_code == 0, result.output
    assert "Repository analysis" in result.output and "kill matrix" in result.output


def test_package_without_docker_writes_tasks_and_twins(tmp_path):
    """`package` with the image check and oracle off (phase 6; the full path is exercised by `make package`)."""
    from gauntlet.config import REPO_ROOT

    if not (REPO_ROOT / "evidence" / "t04a-notes-web" / "kill_matrix.json").is_file():
        pytest.skip("needs the phase-5 sample run evidence")
    out = tmp_path / "clitest"  # any name but "harbor" keeps the evidence in evidence/package/clitest
    try:
        result = runner.invoke(app, ["package", "t04a-notes-web", "--out", str(out), "--no-image-check", "--no-oracle"])
    finally:
        import shutil
        shutil.rmtree(REPO_ROOT / "evidence" / "package" / "clitest", ignore_errors=True)
    assert {p.name for p in out.iterdir()} == {"t04a-notes-web"}
    assert {p.name for p in (tmp_path / "clitest-twins").iterdir()} == {"t04a-notes-web-twin"}
    assert "leak static=ok" in result.output


def test_analyze_requires_existing_repo(tmp_path):
    result = runner.invoke(app, ["analyze", "--repo", str(tmp_path / "missing")])
    assert result.exit_code == 2
