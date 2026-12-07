"""V2 fixes serialization/preflight defects without relaxing executable admission."""
import json
import shutil

import pytest

from gauntlet.drafter.draft import DraftError, parse_draft, parse_second_reference
from gauntlet.drafter.preflight import complete_files_patch, light_import_problems
from gauntlet.validator.patching import PatchError, apply_patch


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg/__init__.py").write_text("")
    (root / "pkg/existing.py").write_text("KEEP = 1\n")
    (root / "tests").mkdir()
    return root


SOURCE = "class FeatureError(ValueError):\n    pass\n\ndef feature():\n    return 3\n"


def draft():
    return {"instruction_md": "Add pkg/feature.py with feature() and FeatureError.",
            "reference_files": {"pkg/feature.py": SOURCE},
            "f2p_tests": {"tests/test_feature.py": "from pkg.feature import feature\ndef test_feature():\n    assert feature() == 3\n"},
            "probe_bindings": {"module": "pkg.feature", "contract_file": "pkg/feature.py"}}


def test_full_sources_become_exact_applicable_diff(repo, tmp_path):
    contents = {"pkg/feature.py": SOURCE, "pkg/existing.py": "KEEP = 1\nNEW = 2\n"}
    patch = complete_files_patch(repo, contents)
    target = tmp_path / "patched"
    shutil.copytree(repo, target)
    apply_patch(target, patch)
    for rel, text in contents.items():
        assert (target / rel).read_text() == text
    assert (repo / "pkg/existing.py").read_text() == "KEEP = 1\n"


@pytest.mark.parametrize("files", [{}, [], {"../escape.py": "x=1"}, {"/escape.py": "x=1"},
                                  {"pkg\\escape.py": "x=1"}, {"pkg/a.py\n": "x=1"},
                                  {"pkg/./a.py": "x=1"}, {"pkg/a.txt": "x=1"}, {"pkg/a\r.py": "x=1"},
                                  {"pkg/a.py": 42}, {"pkg/a.py": ""}])
def test_full_file_transport_rejects_unsafe_or_ambiguous_content(repo, files):
    with pytest.raises(PatchError):
        complete_files_patch(repo, files)


def test_symlink_source_is_rejected(repo, tmp_path):
    outside = tmp_path / "outside.py"
    outside.write_text("SECRET = 1\n")
    (repo / "pkg/link.py").symlink_to(outside)
    with pytest.raises(PatchError, match="symlink"):
        complete_files_patch(repo, {"pkg/link.py": "CHANGED = 1\n"})
    assert outside.read_text() == "SECRET = 1\n"


def test_v2_a_and_b_use_same_static_and_protected_file_checks(repo, tmp_path):
    raw = json.dumps(draft())
    a = parse_draft(raw, repo, ["feature", "FeatureError"], tmp_path / "a", contract_version=2)
    b = parse_second_reference(json.dumps({"reference_files": {"pkg/feature.py": SOURCE}}), repo,
                               "pkg/feature.py", ["feature", "FeatureError"], tmp_path / "b",
                               contract_version=2)
    assert a.patch == b
    assert a.raw == raw
    bad = draft()
    bad["reference_files"]["tests/test_existing.py"] = "def test_override():\n    pass\n"
    with pytest.raises(DraftError, match="modifies tests"):
        parse_draft(json.dumps(bad), repo, ["feature", "FeatureError"], tmp_path / "bad", contract_version=2)
    with pytest.raises(DraftError, match="modifies tests"):
        parse_second_reference(json.dumps(bad), repo, "pkg/feature.py", ["feature", "FeatureError"],
                               tmp_path / "bad-b", contract_version=2)


def test_v1_does_not_silently_accept_v2_or_mixed_representations(repo, tmp_path):
    with pytest.raises(DraftError, match="generator_contract_version=2"):
        parse_draft(json.dumps(draft()), repo, ["feature"], tmp_path)
    mixed = draft()
    mixed["reference_patch"] = "also a patch"
    with pytest.raises(DraftError, match="exactly one"):
        parse_draft(json.dumps(mixed), repo, ["feature"], tmp_path, contract_version=2)


@pytest.fixture
def click(repo, tmp_path):
    (repo / "src/click").mkdir(parents=True)
    (repo / "src/click/__init__.py").write_text("import sys\n")
    (repo / "tests/test_imports.py").write_text("ALLOWED_IMPORTS = {'sys', 'typing'}\n")
    target = tmp_path / "patched-click"
    shutil.copytree(repo, target)
    (target / "src/click/feature.py").write_text("import json\ndef feature():\n    return 1\n")
    return repo, target


def test_import_preflight_follows_new_eager_dependency_without_executing_it(click):
    base, target = click
    (target / "src/click/__init__.py").write_text("from .feature import feature\n")
    (target / "src/click/feature.py").write_text("raise RuntimeError('MUST NOT EXECUTE')\nimport json\n")
    assert "json" in light_import_problems(base, target)[0]


@pytest.mark.parametrize("source", [
    "import sys\ndef feature():\n    from .feature import feature as f\n    return f()\n",
    "import typing\nif typing.TYPE_CHECKING:\n    from .feature import feature\n",
])
def test_local_and_type_checking_imports_preserve_import_budget(click, source):
    base, target = click
    (target / "src/click/__init__.py").write_text(source)
    assert light_import_problems(base, target) == []


def test_preflight_does_not_invent_policy_for_other_repositories(repo, tmp_path):
    assert light_import_problems(repo, tmp_path) == []


def test_exact_edits_preserve_large_existing_module_and_reject_ambiguous_context(repo, tmp_path):
    text = 'def original():\n    return 1\n\n' + '\n'.join(f'def f{i}():\n    return {i}\n' for i in range(200))
    (repo / 'pkg/existing.py').write_text(text)
    patch = complete_files_patch(repo, {'pkg/feature.py': SOURCE},
        {'pkg/existing.py': [{'old': 'def original():\n    return 1\n',
                              'new': 'def original():\n    return 1\n\nEXTRA = 2\n'}]})
    target = tmp_path / 'edits'
    shutil.copytree(repo, target)
    apply_patch(target, patch)
    assert (target / 'pkg/existing.py').read_text() == text.replace('return 1\n', 'return 1\n\nEXTRA = 2\n', 1)
    with pytest.raises(PatchError, match='exactly once'):
        complete_files_patch(repo, {}, {'pkg/existing.py': [{'old': 'def ', 'new': 'def other_'}]})
    with pytest.raises(PatchError, match='exactly once'):
        complete_files_patch(repo, {}, {'pkg/existing.py': [{'old': 'not there', 'new': 'x'}]})


def test_full_file_cannot_drop_existing_functions(repo):
    (repo / 'pkg/existing.py').write_text('def keep():\n    return 1\n')
    with pytest.raises(PatchError, match='omitted existing definitions'):
        complete_files_patch(repo, {'pkg/existing.py': 'NEW = 1\n'})


def test_malformed_unicode_source_is_a_draft_problem(repo):
    with pytest.raises(PatchError, match='invalid Unicode'):
        complete_files_patch(repo, {'pkg/new.py': 'x="\ud800"'})


def test_v2_json_transport_preserves_literal_newlines_and_invalid_regex_escape():
    from gauntlet.drafter.llm import parse_json_object
    raw = '{"source": "def f():\n    return r\"\\d+\"\n"}'
    # Unescaped Python quotes are ambiguous and are never guessed.
    with pytest.raises(ValueError):
        parse_json_object(raw, allow_string_repair=True)
    raw = '{"source": "def f():\n    return 1\n", "regex": "\\d+"}'
    with pytest.raises(ValueError):
        parse_json_object(raw)
    assert parse_json_object(raw, allow_string_repair=True) == {'source': 'def f():\n    return 1\n', 'regex': r'\d+'}
    with pytest.raises(ValueError):
        parse_json_object('{"source":"unfinished', allow_string_repair=True)
    with pytest.raises(ValueError):
        parse_json_object('{"source":"ok"} extra prose', allow_string_repair=True)


def test_failed_edit_reports_real_source_without_automatically_guessing_replacement(repo):
    source = 'def existing(value: int = 1):\n    return value\n'
    (repo / 'pkg/existing.py').write_text(source)
    with pytest.raises(PatchError) as failure:
        complete_files_patch(repo, {}, {'pkg/existing.py': [{'old': 'def existing(value=1):', 'new': 'def new():'}]})
    assert 'Actual source context' in str(failure.value)
    assert '1: def existing(value: int = 1):' in str(failure.value)
    assert (repo / 'pkg/existing.py').read_text() == source


def test_source_block_ids_preserve_constructor_bytes_and_are_baseline_bound(repo, tmp_path):
    from gauntlet.drafter.source_blocks import source_blocks
    rel = 'pkg/existing.py'
    text = 'class Config:\n    def __init__(\n        self, value: int = 1,\n    ) -> None:\n        self.value = value\n'
    (repo / rel).write_text(text)
    blocks = source_blocks(rel, text)
    header = '    def __init__(\n        self, value: int = 1,\n    ) -> None:\n'
    block_id = next(k for k, v in blocks.items() if v == header)
    replacement = header.replace('value: int = 1,', 'value: int = 1, limit: int = 20,')
    patch = complete_files_patch(repo, {}, {rel: [{'old_id': block_id, 'new': replacement}]})
    target = tmp_path / 'block-target'
    shutil.copytree(repo, target)
    apply_patch(target, patch)
    assert (target / rel).read_text() == text.replace(header, replacement)
    assert blocks.keys().isdisjoint(source_blocks(rel, text + '\n').keys())
    assert blocks.keys().isdisjoint(source_blocks('pkg/other.py', text).keys())
    (repo / rel).write_text(text + '\n')
    with pytest.raises(PatchError, match='unknown or stale'):
        complete_files_patch(repo, {}, {rel: [{'old_id': block_id, 'new': replacement}]})


def test_source_blocks_omit_ambiguous_and_one_line_targets():
    from gauntlet.drafter.source_blocks import source_blocks
    text = 'def a():\n    x = 1\n\ndef b():\n    x = 1\n\ndef c(): return 3\n'
    blocks = source_blocks('pkg/x.py', text)
    assert '    x = 1\n' not in blocks.values()
    assert not any('def c' in v for v in blocks.values())


def test_source_block_edits_reject_overlap_and_mixed_selectors(repo):
    from gauntlet.drafter.source_blocks import source_blocks
    rel = 'pkg/existing.py'
    text = 'def original():\n    return 1\n'
    (repo / rel).write_text(text)
    block_id = next(iter(source_blocks(rel, text)))
    op = {'old_id': block_id, 'new': 'def renamed():\n'}
    with pytest.raises(PatchError, match='exactly once'):
        complete_files_patch(repo, {}, {rel: [op, op]})
    with pytest.raises(PatchError, match='exact nonempty'):
        complete_files_patch(repo, {}, {rel: [{**op, 'old': 'def original():\n'}]})
    assert (repo / rel).read_text() == text


def test_edit_catalog_is_bounded_complete_json_and_keeps_constructor_first():
    from gauntlet.drafter.source_blocks import render_source_blocks, source_blocks
    source = 'class Config:\n    def __init__(self, limit=1):\n        self.limit = limit\n'
    source += '\n'.join(f'def unrelated{i}():\n    return {i}\n' for i in range(100))
    rendered = render_source_blocks('pkg/config.py', source, 240)
    assert len(rendered) <= 240
    blocks = json.loads(rendered.split('\n', 1)[1])
    assert any('def __init__' in text for text in blocks.values())
    assert all(source_blocks('pkg/config.py', source)[key] == text for key, text in blocks.items())
    assert render_source_blocks('pkg/config.py', source, 1) == ''


def test_strict_context_caps_oversized_anchor_without_changing_legacy_behavior(repo):
    from gauntlet.drafter.context import build_context
    text = 'def anchor():\n    return 1\n' + '# upstream context\n' * 10000
    (repo / 'pkg/large.py').write_text(text)
    bounded = build_context(repo, 'pkg/large.py', 6000, strict_budget=True)
    legacy = build_context(repo, 'pkg/large.py', 6000)
    assert len(bounded.source_files) < 6500
    assert 'NOT a complete file' in bounded.source_files
    assert len(legacy.source_files) > 100000
