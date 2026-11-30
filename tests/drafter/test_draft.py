"""Draft handling: loose patch normalisation, static checks, instruction finalisation, task source writing."""
import json

import pytest

from gauntlet.drafter.draft import (DraftError, finalise_instruction, normalise_patch, parse_draft,
                                    parse_second_reference, task_id_for, write_task_source)
from gauntlet.models import Anchor, TaskPlan
from gauntlet.validator.task import TaskSource

APP = "def create_app():\n    app = {}\n    register(app)\n    return app\n"


@pytest.fixture
def base(tmp_path):
    root = tmp_path / "repo"
    (root / "pkg").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "pkg" / "__init__.py").write_text("")
    (root / "pkg" / "app.py").write_text(APP)
    (root / "tests" / "test_app.py").write_text("def test_ok():\n    assert True\n")
    return root


def test_wrong_hunk_numbers_and_counts_are_repaired(base):
    sloppy = ("--- a/pkg/app.py\n+++ b/pkg/app.py\n@@ -40,7 +40,9 @@\n def create_app():\n     app = {}\n"
              "+    from pkg.feature import fetch\n+    app['fetch'] = fetch\n     register(app)\n")
    patch = normalise_patch(base, sloppy)
    assert "@@ -1,4 +1,6 @@" in patch and patch.startswith("diff --git a/pkg/app.py b/pkg/app.py")


def test_new_file_and_blank_lines_without_prefix(base):
    patch = normalise_patch(base, "--- /dev/null\n+++ b/pkg/feature.py\n@@ -0,0 +1,4 @@\n+def fetch():\n"
                                  "+    return 1\n\n+X = 2\n")
    assert "new file mode" in patch and "+X = 2" in patch


@pytest.mark.parametrize("bad, message", [
    ("--- a/pkg/app.py\n+++ b/pkg/app.py\n@@ -1 +1 @@\n-nothing like this\n+x\n", "does not match"),
    ("--- a/../etc/passwd\n+++ b/../etc/passwd\n@@ -1 +1 @@\n-a\n+b\n", "unsafe path"),
    ("--- a/pkg/app.py\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n", "deleting"),
    ("--- /dev/null\n+++ b/pkg/app.py\n@@ -0,0 +1 @@\n+x\n", "already exists"),
    ("no diff here", "no file changes"),
])
def test_unusable_patches_are_reported(base, bad, message):
    from gauntlet.validator.patching import PatchError

    with pytest.raises(PatchError, match=message):
        normalise_patch(base, bad)


FEATURE = ("--- /dev/null\n+++ b/pkg/feature.py\n@@ -0,0 +1,6 @@\n+class FetchError(ValueError):\n+    pass\n+\n"
           "+\n+def fetch(url):\n+    return url\n")
GOOD_TEST = "from pkg.feature import fetch\n\n\ndef test_fetch():\n    assert fetch('x') == 'x'\n"


def draft(**overrides):
    data = {"instruction_md": "Add `pkg/feature.py` with `fetch(url)` raising `FetchError`.",
            "reference_patch": FEATURE, "f2p_tests": {"tests/test_feature.py": GOOD_TEST},
            "probe_bindings": {"module": "pkg.feature", "contract_file": "pkg/feature.py"}, "notes": ""}
    data.update(overrides)
    return json.dumps(data)


def test_good_draft_passes_static_checks(base, tmp_path):
    checked = parse_draft(draft(), base, ["fetch", "FetchError"], tmp_path / "w")
    assert checked.contract_file == "pkg/feature.py" and checked.bindings.module == "pkg.feature"


@pytest.mark.parametrize("overrides, message", [
    ({"probe_bindings": {"module": "pkg.other", "contract_file": "pkg/feature.py"}}, "does not match"),
    ({"f2p_tests": {"tests/test_app.py": GOOD_TEST}}, "already exists"),
    ({"f2p_tests": {"pkg/check.py": GOOD_TEST}}, r"test_\*\.py"),
    ({"f2p_tests": {"tests/test_feature.py": "def helper(:\n"}}, "does not parse"),
    ({"f2p_tests": {"tests/test_feature.py": "X = 1\n"}}, "no test functions"),
    ({"instruction_md": "Add a fetch feature."}, "does not name"),
    ({"reference_patch": FEATURE + "--- a/tests/test_app.py\n+++ b/tests/test_app.py\n@@ -1,2 +1,2 @@\n"
      " def test_ok():\n-    assert True\n+    assert 1\n"}, "modifies tests"),
])
def test_static_problems_are_reported(base, tmp_path, overrides, message):
    with pytest.raises(DraftError, match=message):
        parse_draft(draft(**overrides), base, ["fetch", "FetchError"], tmp_path / "w")


def test_missing_contract_symbol(base, tmp_path):
    with pytest.raises(DraftError, match="does not define Other"):
        parse_draft(draft(instruction_md="`pkg/feature.py` fetch FetchError Other"), base,
                    ["fetch", "FetchError", "Other"], tmp_path / "w")


def test_not_json_is_a_draft_error(base, tmp_path):
    with pytest.raises(DraftError, match="not one valid JSON"):
        parse_draft("Here is the JSON you asked for: {", base, ["fetch"], tmp_path / "w")


def test_second_reference(base, tmp_path):
    patch = parse_second_reference(json.dumps({"reference_patch": FEATURE, "notes": ""}), base, "pkg/feature.py",
                                   ["fetch", "FetchError"], tmp_path / "w")
    assert "pkg/feature.py" in patch
    with pytest.raises(DraftError, match="must create pkg/other.py"):
        parse_second_reference(json.dumps({"reference_patch": FEATURE}), base, "pkg/other.py", ["fetch"], tmp_path)


def test_finalise_instruction_replaces_model_security_section():
    text = "# Feature\n\nDo it.\n\n## Security requirements\n\n1. vague\n\n## Acceptance criteria\n\n1. works\n"
    out = finalise_instruction(text, ["Exact sentence one.", "Exact sentence two."])
    assert "vague" not in out and "## Acceptance criteria" in out
    assert out.count("## Security requirements") == 1
    assert "1. Exact sentence one.\n2. Exact sentence two." in out


def test_write_task_source_round_trips(base, tmp_path):
    checked = parse_draft(draft(), base, ["fetch", "FetchError"], tmp_path / "w")
    plan = TaskPlan(template_id="T03", variant_id="b", anchor=Anchor(file="pkg/app.py", symbol="create_app"),
                    touchpoint_level=1, seed=5)
    assert task_id_for(plan, "notes_web") == "t03b-notes-web"
    out = write_task_source(tmp_path / "task", task_id="t03b-notes-web", plan=plan, repo="r", base_sha="abc",
                            checked=checked, instruction="I", patch_b=checked.patch,
                            twin_files={"test_gauntlet_twin_t03.py": "def test_twin_x():\n    assert False\n"},
                            notes="n")
    task = TaskSource(out)
    assert task.spec.f2p_tests == ["tests/test_feature.py"] and task.spec.twin_tests == ["test_gauntlet_twin_t03.py"]
    assert task.patch("b") == checked.patch and task.instruction == "I"


def test_foreign_imports_from_the_contract_module():
    from gauntlet.drafter.draft import foreign_imports

    names = ["fetch", "FetchError"]
    assert foreign_imports("from pkg.feature import fetch, helper\n", "tests/test_x.py", "pkg.feature", names) == ["helper"]
    assert foreign_imports("from .feature import fetch, CONFIG\n", "pkg/app.py", "pkg.feature", names) == ["CONFIG"]
    assert foreign_imports("from pkg import feature\nfeature.fetch()\nfeature._db()\n", "pkg/app.py",
                           "pkg.feature", names) == ["_db"]
    assert foreign_imports("import pkg.feature as f\nf.helper\n", "t.py", "pkg.feature", names) == ["helper"]
    assert foreign_imports("from pkg.feature import fetch, FetchError\n", "t.py", "pkg.feature", names) == []


def test_tests_importing_a_helper_from_the_contract_module_are_rejected(base, tmp_path):
    test = "from pkg.feature import fetch, _helper\n\n\ndef test_fetch():\n    assert fetch('x') == 'x'\n"
    with pytest.raises(DraftError, match="uses _helper from pkg.feature"):
        parse_draft(draft(f2p_tests={"tests/test_feature.py": test}), base, ["fetch", "FetchError"], tmp_path / "w")


# ---- TouchLadder rungs (D52)

def test_touchpoint_rungs_must_name_modified_existing_files():
    from gauntlet.drafter.draft import touchpoint_problems

    changes = {"pkg/feature.py": "added", "pkg/app.py": "modified", "pkg/config.py": "modified"}
    assert touchpoint_problems({"config": ["pkg/config.py"], "exposure": ["pkg/app.py"]}, ["config", "exposure"],
                               changes, "pkg/feature.py") == []
    problems = touchpoint_problems({"config": ["pkg/feature.py"], "errors": ["pkg/app.py"]}, ["config", "exposure"],
                                   changes, "pkg/feature.py")
    assert any("rungs this level does not ask for: errors" in p for p in problems)
    assert any('touchpoints["exposure"] must list' in p for p in problems)
    assert any("outside the contract module" in p for p in problems)
    assert touchpoint_problems({"config": ["pkg/other.py"]}, ["config"], changes, "pkg/feature.py") == [
        'touchpoints["config"]: pkg/other.py is not an existing file modified by reference_patch']


def test_level_zero_needs_no_touchpoints(base, tmp_path):
    assert parse_draft(draft(), base, ["fetch", "FetchError"], tmp_path / "w", rungs=[]).draft.touchpoints == {}
    with pytest.raises(DraftError, match='touchpoints\\["config"\\]'):
        parse_draft(draft(), base, ["fetch", "FetchError"], tmp_path / "w", rungs=["config"])


def test_touchpoint_rules_name_every_rung():
    from gauntlet.drafter.core import LEVEL_RUNGS, touchpoint_rules, touchpoints_spec

    assert "feature module only" in touchpoint_rules(0) and touchpoints_spec(0).startswith("{}")
    for level in (1, 2, 3):
        assert all(f"- {r}:" in touchpoint_rules(level) for r in LEVEL_RUNGS[level])
        assert all(f'"{r}"' in touchpoints_spec(level) for r in LEVEL_RUNGS[level])


def test_fuzzy_hunk_placement_tolerates_misremembered_outer_context():
    from gauntlet.drafter.draft import _apply_hunks

    base = "def a():\n    x = 1\n    y = 2\n    return x + y\n\n\ndef b():\n    return 3\n"
    hunk = [" def a():", "     x = 1", "+    z = 0", "     y = 2", "     return x + y  # misremembered"]
    out = _apply_hunks(base, [hunk], "m.py")
    assert out == "def a():\n    x = 1\n    z = 0\n    y = 2\n    return x + y\n\n\ndef b():\n    return 3\n"
    removed_wrong = [" def a():", "-    x = 99", "+    x = 0"]
    import pytest
    from gauntlet.drafter.draft import PatchError
    with pytest.raises(PatchError):  # a removed line that does not exist is never fuzzed
        _apply_hunks(base, [removed_wrong], "m.py")


def test_touchpoints_are_inferred_from_the_patch_but_rungs_still_need_wiring():
    from gauntlet.drafter.draft import infer_touchpoints, touchpoint_problems
    from gauntlet.models import Draft

    base = Draft(instruction_md="x", reference_patch="p", f2p_tests={"tests/test_x.py": "x"},
                 probe_bindings={}, touchpoints={"bogus": ["a.py"]})
    changes = {"pkg/feature.py": "added", "pkg/cli.py": "modified", "pkg/config.py": "modified",
               "tests/test_x.py": "added"}
    out = infer_touchpoints(base, ["config", "exposure"], changes, "pkg/feature.py")
    assert out.touchpoints == {"config": ["pkg/cli.py", "pkg/config.py"], "exposure": ["pkg/cli.py", "pkg/config.py"]}
    assert "inferred" in out.notes and not touchpoint_problems(out.touchpoints, ["config", "exposure"], changes,
                                                               "pkg/feature.py")
    alone = infer_touchpoints(base, ["config"], {"pkg/feature.py": "added"}, "pkg/feature.py")
    assert touchpoint_problems(alone.touchpoints, ["config"], {"pkg/feature.py": "added"}, "pkg/feature.py")
