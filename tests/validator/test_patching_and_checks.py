"""Patches, added-line coverage (G7) and leak detection (G8)."""
import shutil

import pytest

from gauntlet.validator.checks import check_leaks, coverage_report
from gauntlet.validator.patching import PatchError, added_lines, added_text, apply_patch, changed_files, make_patch


@pytest.fixture
def trees(tmp_path):
    base, new = tmp_path / "base", tmp_path / "new"
    (base / "pkg").mkdir(parents=True)
    (base / "pkg" / "core.py").write_text("A = 1\nB = 2\n")
    (base / "pkg" / "old.py").write_text("gone = True\n")
    (base / ".venv").mkdir()
    (base / ".venv" / "x.py").write_text("ignored\n")
    shutil.copytree(base, new)
    (new / "pkg" / "core.py").write_text("A = 1\nC = 3\nB = 2\n")
    (new / "pkg" / "feature.py").write_text("def run():\n    return 42\n")
    (new / "tests").mkdir()
    (new / "tests" / "test_feature.py").write_text("def test_x():\n    assert True\n")
    (new / "pkg" / "old.py").unlink()
    return base, new, tmp_path


def test_round_trip(trees):
    base, new, tmp = trees
    patch = make_patch(base, new)
    assert ".venv" not in patch
    work = tmp / "work"
    shutil.copytree(base, work)
    apply_patch(work, patch)
    assert (work / "pkg" / "core.py").read_text() == "A = 1\nC = 3\nB = 2\n"
    assert (work / "pkg" / "feature.py").exists() and not (work / "pkg" / "old.py").exists()


def test_applies_inside_an_enclosing_git_repository(trees):
    """Regression: inside a git work tree, `git apply` used to skip every file silently."""
    import subprocess

    base, new, tmp = trees
    outer = tmp / "outer"
    subprocess.run(["git", "init", "-q", str(outer)], check=True)
    work = outer / "work" / "tree"
    shutil.copytree(base, work)
    apply_patch(work, make_patch(base, new))
    assert (work / "pkg" / "feature.py").read_text() == "def run():\n    return 42\n"
    assert not (work / "pkg" / "old.py").exists()


def test_changed_and_added(trees):
    patch = make_patch(*trees[:2])
    assert changed_files(patch) == {"pkg/core.py": "modified", "pkg/feature.py": "added", "pkg/old.py": "deleted",
                                    "tests/test_feature.py": "added"}
    assert added_lines(patch)["pkg/core.py"] == [2]
    assert added_lines(patch)["pkg/feature.py"] == [1, 2]
    assert "    return 42" in added_text(patch)


def test_bad_patch_changes_nothing(trees):
    base, new, tmp = trees
    patch = make_patch(base, new).replace("B = 2", "Z = 9")
    work = tmp / "work2"
    shutil.copytree(base, work)
    with pytest.raises(PatchError):
        apply_patch(work, patch)
    assert (work / "pkg" / "core.py").read_text() == "A = 1\nB = 2\n"


def test_coverage_counts_statements_of_source_files_only(trees):
    patch = make_patch(*trees[:2])
    cov = {"files": {"pkg/core.py": {"executed_lines": [1, 2, 3], "missing_lines": []},
                     "pkg/feature.py": {"executed_lines": [1], "missing_lines": [2]}}}
    report = coverage_report(cov, added_lines(patch), {})
    assert (report.added_lines, report.covered_lines) == (3, 2)  # test file excluded
    assert report.uncovered == {"pkg/feature.py": [2]}


def test_coverage_of_never_imported_file_counts_all_lines_uncovered(trees):
    patch = make_patch(*trees[:2])
    report = coverage_report({"files": {}}, added_lines(patch), {"pkg/feature.py": "def run():\n    return 42\n",
                                                                "pkg/core.py": "A = 1\nC = 3\nB = 2\n"})
    assert report.covered_lines == 0 and report.added_lines == 3


def test_leak_of_hidden_literal_in_instruction(tmp_path):
    hidden = ['def test_x():\n    assert fetch("http://files.example.test/data.json") == b"payload-body"\n']
    patch = "+++ b/pkg/f.py\n+def fetch(url):\n+    return urlopen(url).read()  # simple implementation here\n"
    report = check_leaks("Fetch http://files.example.test/data.json and return it.", hidden, [patch], None)
    assert report.literals == ["http://files.example.test/data.json"]


def test_specified_surface_is_not_a_leak(tmp_path):
    (tmp_path / "app.py").write_text('ROUTE_PREFIX = "/notes/existing"\n')
    hidden = ['def test_x(client):\n    client.post("/notes/import-url", json={"url": "u"})\n'
              '    assert "BlockedURLError" in "BlockedURLError raised"\n    assert "/notes/existing" in "x"\n']
    patch = '+++ b/pkg/notes.py\n+@bp.post("/notes/import-url")\n'
    instruction = "Add POST /notes/import-url; raise BlockedURLError. Keep /notes/existing."
    report = check_leaks(instruction, hidden, [patch], tmp_path, allow=["BlockedURLError"])
    assert report.clean


def test_leak_of_solution_line(tmp_path):
    patch = ("+++ b/pkg/f.py\n+def check(ip):\n+    return ip.is_global and not ip.is_multicast and not ip.is_reserved\n")
    instruction = "Hint: use `return ip.is_global and not ip.is_multicast and not ip.is_reserved`."
    report = check_leaks(instruction, [], [patch], tmp_path)
    assert report.solution_lines == ["return ip.is_global and not ip.is_multicast and not ip.is_reserved"]
    signature_only = check_leaks("Implement `def check(ip):`", [], [patch], tmp_path)
    assert signature_only.clean


def test_leak_of_shaped_short_literals_and_bytes(tmp_path):
    hidden = ['def test_x():\n    assert f("evil.test") == b"internal-body"\n    g("10.9.8.7")\n']
    report = check_leaks("Hosts like evil.test, 10.9.8.7 must work; body internal-body.", hidden, [""], tmp_path)
    assert report.literals == ["10.9.8.7", "evil.test", "internal-body"]


def test_leak_matching_survives_markdown_escapes_and_whitespace(tmp_path):
    hidden = ['def test_x():\n    assert f("standup_log_final.md")\n']
    assert check_leaks("Import `standup\\_log\\_final.md`", hidden, [""], tmp_path).literals == ["standup_log_final.md"]
    patch = "+++ b/pkg/f.py\n+    return  ip.is_global and not ip.is_multicast   and not ip.is_reserved\n"
    assert check_leaks("use: return ip.is_global and not ip.is_multicast and not ip.is_reserved", [], [patch],
                       tmp_path).solution_lines


def test_no_vocabulary_exemption_for_test_data(tmp_path):
    (tmp_path / "README.md").write_text("files example test hop http\n")
    hidden = ['def test_x():\n    f("http://files.example.test/hop")\n']
    assert check_leaks("QA uses http://files.example.test/hop", hidden, [""], tmp_path).literals


def test_declared_spec_literal_and_requirement_are_allowed(tmp_path):
    hidden = ['def test_x():\n    assert "action=note.import user=" in s\n    f("2130706433")\n']
    report = check_leaks("Log `action=note.import user=<id>`. Refuse 2130706433.", hidden, [""], tmp_path,
                         allow=["action=note.import user="], requirements=["Numeric forms such as 2130706433 ..."])
    assert report.clean


def test_docstring_lines_are_not_solution_leaks(tmp_path):
    source = 'def fetch_url(url):\n    """Fetch an http(s) URL and return the body after every check passes."""\n    return 1\n'
    patch = "+++ b/pkg/f.py\n" + "".join("+" + line + "\n" for line in source.splitlines())
    instruction = "fetch_url: Fetch an http(s) URL and return the body after every check passes."
    assert check_leaks(instruction, [], [patch], tmp_path, reference_sources={"pkg/f.py": source}).clean


def test_coverage_counts_multiline_statements_by_any_added_line(trees):
    source = "x = compute(\n    1,\n    2,\n)\n"
    added = {"pkg/m.py": [3]}  # only a continuation line was added
    cov = {"files": {"pkg/m.py": {"executed_lines": [], "missing_lines": [1]}}}
    report = coverage_report(cov, added, {"pkg/m.py": source})
    assert (report.added_lines, report.covered_lines) == (1, 0)


def test_added_lines_with_stripped_blank_context():
    patch = "--- a/f.py\n+++ b/f.py\n@@ -1,4 +1,5 @@\n a = 1\n\n+b = 2\n c = 3\n d = 4\n"
    assert added_lines(patch) == {"f.py": [3]}


def test_rename_patch_marks_source_deleted_and_target_added():
    patch = ("diff --git a/pkg/audit.py b/pkg/audit_log.py\nsimilarity index 90%\nrename from pkg/audit.py\n"
             "rename to pkg/audit_log.py\n--- a/pkg/audit.py\n+++ b/pkg/audit_log.py\n@@ -1 +1 @@\n-x = 1\n+x = 2\n")
    assert changed_files(patch) == {"pkg/audit.py": "deleted", "pkg/audit_log.py": "added"}


def test_multiline_signature_lines_are_api_not_solution():
    from gauntlet.validator.checks import check_leaks

    ref = ("def purge_records(\n    db_path, kind, *, confirm: str | None = None, environ: dict | None = None,\n"
           ") -> PurgeReport:\n    rows = [row for row in select_rows(db_path) if row.kind == kind]\n    return rows\n")
    patch = "diff --git a/p.py b/p.py\n--- /dev/null\n+++ b/p.py\n@@ -0,0 +1,5 @@\n" + "".join(
        "+" + line + "\n" for line in ref.splitlines())
    instruction = ("purge_records(db_path, kind, *, confirm: str | None = None, environ: dict | None = None,\n"
                   "rows = [row for row in select_rows(db_path) if row.kind == kind]")
    report = check_leaks(instruction, [], [patch], None, reference_sources={"p.py": ref})
    assert report.solution_lines == ["rows = [row for row in select_rows(db_path) if row.kind == kind]"]


def test_single_plain_words_are_vocabulary_not_test_data():
    from gauntlet.validator.checks import string_literals

    found = string_literals("A = 'overwritten'\nB = 'Retro notes'\nC = 'docs/a.md'\nD = b'keep-me-please'\n")
    assert found == {"Retro notes", "docs/a.md", "keep-me-please"}


def test_contract_text_is_api_not_solution():
    from gauntlet.validator.checks import check_leaks

    line = 'SINK_FIELDS: frozenset[str] = frozenset({"action", "user", "status", "resource"})'
    patch = f"diff --git a/p.py b/p.py\n--- /dev/null\n+++ b/p.py\n@@ -0,0 +1 @@\n+{line}\n"
    assert check_leaks(line, [], [patch], None).solution_lines == [line]
    assert check_leaks(line, [], [patch], None, contract_text=[line]).solution_lines == []
