import hashlib
import io
import json
from pathlib import Path
import tarfile

import pytest

from gauntlet import pipeline
from gauntlet.config import Settings
from scripts.historical_factory_pin import HistoricalValidationPin, permitted_docker_change, sha


def fixture_pin(tmp_path, monkeypatch):
    root = tmp_path / 'live'; sources = tmp_path / 'pin/sources'
    (root / 'validator').mkdir(parents=True); (sources / 'validator').mkdir(parents=True)
    paths = ('validator', 'Dockerfile.base')
    monkeypatch.setattr(pipeline, 'CODE_DIGEST_PATHS', paths)
    recorded = {'validator/check.py': b'reference_rule = 1\n', 'Dockerfile.base': b'old environment\n'}
    live = dict(recorded, **{'Dockerfile.base': b'new environment with less\n'})
    for name, data in recorded.items():
        (sources / name).write_bytes(data); (root / name).write_bytes(live[name])
    profile = b'{"p2p_tests": []}\n'; (sources.parent / 'profile.json').write_bytes(profile)
    manifest = dict(schema_version=1, digest_paths=list(paths), historical_p2p=2410,
                    profile_sha256=sha(profile),
                    settings_fields=['coverage_min', 'reference_reruns', 'test_timeout_s', 'base_image'],
                    files={name: dict(historical_sha256=sha(data), required_live_sha256=sha(live[name])) for name, data in recorded.items()},
                    historical_source_digest=pipeline._digest_dir([sources / n for n in sorted(recorded)], sources))
    path = sources.parent / 'manifest.json'; path.write_text(json.dumps(manifest))
    return HistoricalValidationPin(path, root)


@pytest.mark.parametrize('changed_path', ['validator/check.py', 'Dockerfile.base'])
def test_current_validator_drift_is_rejected_instead_of_reusing_old_cache(tmp_path, monkeypatch, changed_path):
    pin = fixture_pin(tmp_path, monkeypatch)
    (pin.root / changed_path).write_text('unrecorded change\n')
    with pytest.raises(ValueError, match='Live validator input changed'):
        pin.validator_digest(Settings())


def test_changed_snapshot_or_added_validator_file_is_rejected(tmp_path, monkeypatch):
    pin = fixture_pin(tmp_path, monkeypatch)
    (pin.sources / 'validator/check.py').write_text('reference_rule = 0\n')
    with pytest.raises(ValueError, match='Historical source snapshot changed'):
        pin.verify()
    (pin.sources / 'validator/check.py').write_text('reference_rule = 1\n')
    (pin.root / 'validator/new_rule.py').write_text('extra = True\n')
    with pytest.raises(ValueError, match='input file set changed'):
        pin.verify()


def test_cache_read_is_bound_to_historical_digest_and_never_validates(tmp_path, monkeypatch):
    pin = fixture_pin(tmp_path, monkeypatch)
    source = tmp_path / 'task'; source.mkdir(); (source / 'instruction.md').write_text('feature')
    settings = Settings(evidence_dir=tmp_path / 'evidence')
    source_digest = pipeline._digest_dir(list(source.rglob('*')), source)
    key = sha((source_digest + pin.validator_digest(settings)).encode())
    cache = tmp_path / 'cache'; entry = cache / key; entry.mkdir(parents=True)
    expected = {'ship': True, 'counts': {'p2p': 2410}}
    (entry / 'result.json').write_text(json.dumps(expected))
    with tarfile.open(entry / 'evidence.tar.gz', 'w:gz') as tar:
        data = b'recorded proof only'; info = tarfile.TarInfo('README.md'); info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    def forbidden(*args, **kwargs):
        raise AssertionError('A recorded replay must never execute validation')
    monkeypatch.setattr(pipeline, 'run_validation', forbidden)
    assert pin.load(source, settings, cache, lambda _: None, 1) == expected
    assert (settings.evidence_dir / source.name / 'README.md').read_bytes() == data
    assert list(pin.receipts) == [key]
    with pytest.raises(RuntimeError, match='Historical validation replay miss'):
        pin.load(source, settings.model_copy(update={'coverage_min': 0.99}), cache, lambda _: None, 1)
    (entry / 'evidence.tar.gz').unlink()
    with pytest.raises(RuntimeError, match='Historical validation replay miss'):
        pin.load(source, settings, cache, lambda _: None, 1)


def test_unknown_docker_change_is_not_admitted_by_pin_creation():
    old = b'# git: repository at the base commit; inotify-tools: honeytoken access watcher (D10)\nRUN git inotify-tools ca-certificates \\\n'
    new = old.replace(b'# git: repository at the base commit;', b'# less: upstream CLI pager tests;').replace(b'ca-certificates ', b'ca-certificates less ')
    assert permitted_docker_change(old, new)
    assert not permitted_docker_change(old, new + b'RUN disable-validation\n')
