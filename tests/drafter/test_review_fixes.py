"""Regression tests for the phase-4 adversarial review findings (code-1, -2, -3, -6, -7, -8)."""
import shutil
from pathlib import Path

import pytest

import gauntlet.pipeline as pipeline
from gauntlet.config import REPO_ROOT, Settings
from gauntlet.drafter.draft import normalise_patch
from gauntlet.validator.backends import InfrastructureError, protected_touches
from gauntlet.validator.patching import PatchError

SHIPPED = REPO_ROOT / "tasks_out" / "sources" / "t04c-notes-web"


def test_code1_repair_evidence_has_no_per_process_noise():
    raw = ("E  where <built-in method lower of str object at 0xf86243d4f090> = 'x'.lower\n"
           "E  file /tmp/pytest-of-agent/pytest-3/test_x0/dest/a.txt")
    assert pipeline.stable_message(raw) == ("E  where <built-in method lower of str object at 0x...> = 'x'.lower\n"
                                            "E  file /tmp/pytest/test_x0/dest/a.txt")
    assert pipeline.stable_message("status 0x1f stays") == "status 0x1f stays"  # short hex values are data


def test_code2_infrastructure_errors_are_raised_and_never_cached(tmp_path, monkeypatch):
    import gauntlet.validator.backends as backends
    import gauntlet.validator.core as core

    source = tmp_path / "task"
    shutil.copytree(SHIPPED, source)
    monkeypatch.setattr(backends, "DockerRepoBackend", lambda *a, **k: object())

    def broken(*a, **k):
        raise InfrastructureError("Docker is not available")

    monkeypatch.setattr(core, "validate", broken)
    settings = Settings(evidence_dir=tmp_path / "ev", work_dir=tmp_path / "work")
    with pytest.raises(InfrastructureError):
        pipeline.run_validation(source, settings, tmp_path / "vcache", lambda m: None, 1)
    assert not (tmp_path / "vcache").exists() or not any((tmp_path / "vcache").iterdir())


def test_code3_digest_covers_templates_and_settings():
    assert "docs/TEMPLATES.yaml" in pipeline.CODE_DIGEST_PATHS and "gauntlet/models.py" in pipeline.CODE_DIGEST_PATHS
    base = Settings()
    assert pipeline.validator_digest(base) != pipeline.validator_digest(base.model_copy(update={"coverage_min": 0.5}))
    assert pipeline.validator_digest(base) == pipeline.validator_digest(Settings())


@pytest.mark.parametrize("name", ["pytest.toml", ".pytest.toml", ".pytest.ini"])
def test_code6_dedicated_pytest_config_files_are_protected(name):
    patch = f"diff --git a/{name} b/{name}\n--- /dev/null\n+++ b/{name}\n@@ -0,0 +1 @@\n+[pytest]\n"
    assert protected_touches(patch) == [name]


def test_code7_non_utf8_base_file_is_a_draft_error(tmp_path):
    (tmp_path / "data.bin").write_bytes(b"\xff\xfe\x00binary")
    with pytest.raises(PatchError, match="not a UTF-8 text file"):
        normalise_patch(tmp_path, "--- a/data.bin\n+++ b/data.bin\n@@ -1 +1 @@\n-x\n+y\n")


def test_code8_paths_outside_the_gauntlet_root_are_shown_absolute(tmp_path):
    assert pipeline._display(REPO_ROOT / "evidence" / "x") == "evidence/x"
    assert pipeline._display(tmp_path / "ev") == str((tmp_path / "ev").resolve())
