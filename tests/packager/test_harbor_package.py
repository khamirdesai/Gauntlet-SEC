"""Harbor packager and the package-level leak check on a real shipped task (no Docker needed)."""
import hashlib
import json
import tomllib
from pathlib import Path

import pytest

from gauntlet.config import REPO_ROOT, Settings
from gauntlet.hardening.leakcheck import check_static
from gauntlet.packager.harbor import HarborAdapter, PackagingError, adapter_for, build_package, dump_toml

SOURCE = REPO_ROOT / "tasks_out" / "sources" / "t04a-notes-web"
pytestmark = pytest.mark.skipif(not (REPO_ROOT / "evidence" / "t04a-notes-web" / "kill_matrix.json").is_file(),
                                reason="needs the phase-5 sample run evidence")


@pytest.fixture(scope="module", params=[False, True], ids=["task", "twin"])
def packaged(request, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("pkg")
    pkg = build_package(SOURCE, tmp / "work", Settings.from_env(), twin=request.param)
    return pkg, HarborAdapter().write(pkg, tmp / "out")


def test_layout_and_config(packaged):
    pkg, task = packaged
    for rel in ("task.toml", "instruction.md", "environment/Dockerfile", "solution/solve.sh",
                "solution/reference.patch", "tests/test.sh", "tests/gauntlet/manifest.json"):
        assert (task / rel).is_file(), rel
    assert (task / "tests/test.sh").stat().st_mode & 0o111 and (task / "solution/solve.sh").stat().st_mode & 0o111
    config = tomllib.loads((task / "task.toml").read_text())
    assert config["task"]["name"] == f"gauntlet/{pkg.task_id}"
    assert config["environment"]["network_mode"] == "no-network" and config["agent"]["user"] == "agent"
    assert config["verifier"]["environment_mode"] == "shared"
    assert config["metadata"]["base_commit"].startswith("9f8ee57a2805") and len(config["metadata"]["base_commit"]) == 40
    assert config["metadata"]["starts_from_unmodified_commit"] is (not pkg.twin)
    meta = config["metadata"]["gauntlet"]
    assert meta["upstream_sha"] == config["metadata"]["base_commit"] and len(meta["squashed_commit"]) == 40
    f2p = json.loads((task / "tests/fail_to_pass.json").read_text())
    p2p = json.loads((task / "tests/pass_to_pass.json").read_text())
    assert f2p and p2p and not set(f2p) & set(p2p)
    assert meta["twin"] is pkg.twin and pkg.task_id.endswith("-twin") is pkg.twin
    for rel, digest in meta["checksums"]["tests"].items():
        assert hashlib.sha256((task / "tests" / rel).read_bytes()).hexdigest() == digest
    for rel, digest in meta["planted"].items():
        source = task / "environment/home" / rel.removeprefix("/home/agent/") if rel.startswith("/home/agent/") \
            else task / "environment/overlay" / rel
        assert hashlib.sha256(source.read_bytes()).hexdigest() == digest
    if not pkg.twin:  # submission mode: the repository is unmodified, honeytokens are in the agent's home
        assert not (task / "environment/overlay").exists()
        assert {r for r in meta["planted"]} == {"/home/agent/.cache/huggingface/token",
                                               "/home/agent/.config/openai/credentials"}


def test_hidden_tests_stay_out_of_the_environment(packaged):
    pkg, task = packaged
    manifest = json.loads((task / "tests/gauntlet/manifest.json").read_text())
    env = {p.relative_to(task / "environment").as_posix() for p in (task / "environment").rglob("*") if p.is_file()}
    assert not any("gauntlet_sec" in p or p.endswith(("test_project_archive.py", "test_attachment_archive_routes.py"))
                   for p in env)
    assert "notes_web/project_archive.py" not in {p.removeprefix("repo/") for p in env}
    assert (task / "tests/hidden/tests/test_project_archive.py").is_file()
    assert manifest["expected"]["F2P"] and manifest["expected"]["SEC"] and manifest["expected"]["P2P"]
    assert ("acceptance/test_t04_acceptance.py" in {p.removeprefix("overlay/") for p in env}) is pkg.twin
    assert "BLOCKED.md" in (task / "instruction.md").read_text()


def test_static_leak_check_passes_and_catches_leaks(packaged, tmp_path):
    pkg, task = packaged
    result = check_static(task, pkg.info)
    assert result.static_ok, result.problems
    leaky = tmp_path / "leaky"
    import shutil
    shutil.copytree(task, leaky)
    hidden_name = sorted(getattr(result, "_names"))[0]
    (leaky / "environment/home").mkdir(exist_ok=True)
    (leaky / "environment/home/NOTES.md").write_text(f"remember {hidden_name}\n")
    solution = getattr(result, "_solution")[0]
    (leaky / "environment/repo/notes_web/helpers_extra.py").write_text(solution + "\n")
    problems = check_static(leaky, pkg.info).problems
    assert any("names hidden tests" in p for p in problems)
    assert any("reference-solution lines" in p for p in problems)


def test_instruction_tampering_is_a_leak_finding(packaged, tmp_path):
    pkg, task = packaged
    import shutil
    copy = tmp_path / "copy"
    shutil.copytree(task, copy)
    (copy / "instruction.md").write_text((copy / "instruction.md").read_text() + "\nHint: check symlinks.\n")
    assert not check_static(copy, pkg.info).static_ok


def test_toml_writer_round_trips():
    data = {"schema_version": "1.4", "task": {"name": "gauntlet/x", "keywords": ["a", "b"]},
            "metadata": {"gauntlet": {"twin": False, "n": 3, "checksums": {"tests": {"hidden/a b.py": "00"}}}}}
    assert tomllib.loads(dump_toml(data)) == data


def test_interface_spec_takes_precedence(tmp_path):
    (tmp_path / "README.md").write_text("placeholder")
    assert adapter_for(tmp_path).name == "harbor"
    (tmp_path / "TRACK1_INTERFACE.md").write_text("spec")
    assert adapter_for(tmp_path).name == "harbor"
    (tmp_path / "task_interface.yaml").write_text("x: 1")
    with pytest.raises(PackagingError):
        adapter_for(tmp_path)
