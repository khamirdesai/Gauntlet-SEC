"""Git identity checks must reject valid-but-wrong and malformed object packs."""
from pathlib import Path
import subprocess

import pytest

from scripts.verify_pristine_release import verify_pack
from scripts.verify_submission import AuditError


@pytest.fixture
def object_pack(tmp_path):
    repo = tmp_path / "source"; repo.mkdir()
    def git(*args, **kwargs):
        return subprocess.check_output(["git", "-C", str(repo), *args], **kwargs)
    git("init", "-q")
    (repo / "sample.py").write_text("value = 42\n")
    git("add", "sample.py")
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "fixture")
    sha = git("rev-parse", "HEAD", text=True).strip(); tree = git("rev-parse", "HEAD^{tree}", text=True).strip()
    objects = [sha] + [x.split(" ", 1)[0] for x in git("rev-list", "--objects", "HEAD^{tree}", text=True).splitlines()]
    pack = tmp_path / "upstream.pack"
    pack.write_bytes(git("pack-objects", "--stdout", input=("\n".join(objects) + "\n").encode()))
    return pack, sha, tree


def test_exact_object_graph_is_accepted(object_pack):
    pack, sha, tree = object_pack
    assert verify_pack(pack, sha, tree) == 3


def test_another_tree_is_not_the_recorded_baseline(object_pack):
    pack, sha, _ = object_pack
    with pytest.raises(AuditError, match="tree differs"):
        verify_pack(pack, sha, "0" * 40)


def test_damaged_pack_cannot_authenticate_source(object_pack):
    pack, sha, tree = object_pack
    data = bytearray(pack.read_bytes()); data[-1] ^= 1; pack.write_bytes(data)
    with pytest.raises(subprocess.CalledProcessError):
        verify_pack(pack, sha, tree)
