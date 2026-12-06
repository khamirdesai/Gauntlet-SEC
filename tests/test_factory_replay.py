from pathlib import Path
from types import SimpleNamespace
import pytest
from scripts import factory_replay as replay
from gauntlet.config import Settings


def test_validation_cache_miss_never_executes_fresh_validation(tmp_path,monkeypatch):
    src=tmp_path/'task';src.mkdir();(src/'instruction.md').write_text('request')
    monkeypatch.setattr(replay.pipeline,'validator_digest',lambda _: 'digest')
    def fresh(*args,**kwargs):raise AssertionError('Fresh validation must not run')
    monkeypatch.setattr(replay,'ORIGINAL_VALIDATE',fresh)
    with pytest.raises(RuntimeError,match='Validation replay miss'):
        replay.require_cached(src,Settings(),tmp_path/'cache',lambda _:None,1)


def test_profile_tree_mismatch_never_falls_back_to_analyze(tmp_path,monkeypatch):
    evidence=tmp_path/'evidence';(evidence/'click').mkdir(parents=True)
    original=replay.REPO_ROOT/'evidence/click/profile.json'
    (evidence/'click/profile.json').write_bytes(original.read_bytes())
    monkeypatch.setattr(replay.subprocess,'run',lambda *a,**k:SimpleNamespace(stdout='incorrect-tree\n'))
    with pytest.raises(RuntimeError,match='Recorded profile'):
        replay.cached_profile(Path('click'),'pinned',Settings(evidence_dir=evidence),lambda _:None)
