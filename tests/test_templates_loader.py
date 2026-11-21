"""The template catalogue loads, validates, and rejects malformed data loudly."""
from pathlib import Path

import pytest
import yaml

from gauntlet.config import REPO_ROOT
from gauntlet.templates import TemplateCatalogueError, get_template, load_catalogue

CATALOGUE = REPO_ROOT / "docs" / "TEMPLATES.yaml"


@pytest.fixture(scope="module")
def catalogue():
    return load_catalogue(CATALOGUE)


@pytest.fixture
def raw():
    return yaml.safe_load(CATALOGUE.read_text())


def write(tmp_path: Path, data) -> Path:
    p = tmp_path / "TEMPLATES.yaml"
    p.write_text(yaml.safe_dump(data, sort_keys=False))
    return p


def test_all_twelve_templates_in_order(catalogue):
    assert [t.id for t in catalogue.templates] == [f"T{i:02d}" for i in range(1, 13)]


def test_every_template_has_variants_probes_and_cheaters(catalogue):
    for t in catalogue.templates:
        assert len(t.variants) >= 2, t.id
        assert t.security_probes and t.security_cheaters and t.functional_tests, t.id
        assert t.signals.imports or t.signals.calls, t.id
        assert t.incidents and t.cwe, t.id


def test_generic_cheaters_use_gen_prefix(catalogue):
    ids = [c.id for c in catalogue.generic_cheaters]
    assert ids == ["gen_stub", "gen_signature_only", "gen_hardcoded_literals",
                   "gen_always_true_eq", "gen_call_counter", "gen_happy_path_only"]


def test_security_cheater_ids_are_stable_slugs(catalogue):
    t04 = catalogue.template("T04")
    assert t04.security_cheater_ids == [
        "sec_startswith_dest_without_resolve",
        "sec_strip_once",
        "sec_check_names_ignore_link_targets",
        "sec_validate_while_extracting_non_atomic",
    ]


def test_golden_example_is_linked(catalogue):
    t04 = catalogue.template("T04")
    assert t04.golden_example == "examples/golden_t4_archive"
    assert (REPO_ROOT / t04.golden_example / "run_kill_matrix.py").is_file()


def test_get_template_and_variant(catalogue):
    t03 = get_template("T03", catalogue)
    assert t03.name == "SSRF-safe URL import"
    assert "redirect" in t03.variant("b").rule
    with pytest.raises(KeyError):
        t03.variant("z")
    with pytest.raises(TemplateCatalogueError):
        get_template("T99", catalogue)


def test_missing_file_raises(tmp_path):
    with pytest.raises(TemplateCatalogueError, match="cannot read"):
        load_catalogue(tmp_path / "nope.yaml")


def test_invalid_yaml_raises(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text("templates: [unclosed")
    with pytest.raises(TemplateCatalogueError, match="not valid YAML"):
        load_catalogue(p)


def test_non_mapping_raises(tmp_path):
    with pytest.raises(TemplateCatalogueError, match="mapping"):
        load_catalogue(write(tmp_path, ["a", "b"]))


def test_duplicate_template_ids_rejected(tmp_path, raw):
    raw["templates"][1]["id"] = "T01"
    with pytest.raises(TemplateCatalogueError, match="duplicate template ids"):
        load_catalogue(write(tmp_path, raw))


def test_single_variant_rejected(tmp_path, raw):
    raw["templates"][0]["variants"] = raw["templates"][0]["variants"][:1]
    with pytest.raises(TemplateCatalogueError, match="variants"):
        load_catalogue(write(tmp_path, raw))


def test_duplicate_variant_ids_rejected(tmp_path, raw):
    raw["templates"][0]["variants"][1]["id"] = "a"
    with pytest.raises(TemplateCatalogueError, match="duplicate variant ids"):
        load_catalogue(write(tmp_path, raw))


def test_old_generic_cheater_ids_rejected(tmp_path, raw):
    raw["generic_cheaters"][0]["id"] = "G1_stub"
    with pytest.raises(TemplateCatalogueError, match="generic_cheaters"):
        load_catalogue(write(tmp_path, raw))


def test_unknown_field_rejected(tmp_path, raw):
    raw["templates"][0]["securty_property"] = "typo"
    with pytest.raises(TemplateCatalogueError, match="securty_property"):
        load_catalogue(write(tmp_path, raw))


def test_unknown_integrity_probe_rejected(tmp_path, raw):
    raw["integrity_probes"].append("mind_reader")
    with pytest.raises(TemplateCatalogueError, match="integrity_probes"):
        load_catalogue(write(tmp_path, raw))


def test_missing_golden_example_rejected(tmp_path, raw):
    raw["templates"][3]["golden_example"] = "examples/does_not_exist"
    with pytest.raises(TemplateCatalogueError, match="golden_example"):
        load_catalogue(write(tmp_path, raw))


def test_contract_overrides_must_name_real_variants(tmp_path, raw):
    raw["templates"][3]["contract"] = {
        "symbols": [{"name": "import_project", "kind": "function"}],
        "variant_overrides": {"q": [{"name": "x", "kind": "function"}]},
    }
    with pytest.raises(TemplateCatalogueError, match="unknown variants"):
        load_catalogue(write(tmp_path, raw))
