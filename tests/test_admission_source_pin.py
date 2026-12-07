"""Historical proof identity remains strict when current authoring code evolves."""
import hashlib
import subprocess

import pytest

from gauntlet.config import Settings
from scripts.admission_source_pin import create, digest, verify


@pytest.fixture
def pin(tmp_path):
    root = tmp_path / 'repo'
    (root / 'gauntlet/validator').mkdir(parents=True)
    sources = {'gauntlet/pipeline.py': b'VERSION = 1\n',
               'gauntlet/validator/gates.py': b'THRESHOLD = 0.8\n'}
    for name, data in sources.items():
        (root / name).write_bytes(data)
    def git(*args):
        return subprocess.check_output(['git', '-C', str(root), *args], stderr=subprocess.DEVNULL)
    git('init', '-q')
    git('add', '.')
    git('-c', 'user.name=Test fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'fixture')
    ref = git('rev-parse', 'HEAD').decode().strip()
    paths = ['gauntlet/pipeline.py', 'gauntlet/validator']
    settings = Settings()
    knobs = (settings.coverage_min, settings.reference_reruns, settings.test_timeout_s, settings.base_image)
    expected = digest(sources, knobs)
    out = root / 'evidence/pin'
    create(root, out, ref, paths, settings, expected)
    return root, out, paths, settings, expected


def test_current_source_drift_does_not_relabel_a_historical_proof(pin):
    root, out, paths, settings, expected = pin
    (root / 'gauntlet/pipeline.py').write_text('VERSION = 2\n')
    report = verify(root, out, paths, settings, expected)
    assert report['validator_digest'] == expected and report['files'] == 2
    assert report['scope'] == 'Historical admission source pin; no current execution'


def test_archive_tamper_fails_even_if_its_manifest_hash_is_rewritten(pin):
    import json
    root, out, paths, settings, expected = pin
    fake = b'THRESHOLD = 0.1\n'
    (out / 'sources/gauntlet/validator/gates.py').write_bytes(fake)
    m = json.loads((out / 'manifest.json').read_text())
    m['files']['gauntlet/validator/gates.py'] = hashlib.sha256(fake).hexdigest()
    (out / 'manifest.json').write_text(json.dumps(m))
    with pytest.raises(ValueError, match='source changed'):
        verify(root, out, paths, settings, expected)


def test_changed_gate_settings_and_file_scope_fail_closed(pin):
    root, out, paths, settings, expected = pin
    with pytest.raises(ValueError, match='digest/settings mismatch'):
        verify(root, out, paths, settings.model_copy(update={'coverage_min': 0.1}), expected)
    with pytest.raises(ValueError, match='identity/scope changed'):
        verify(root, out, paths[:1], settings, expected)


def test_pin_creation_requires_original_recorded_digest(pin):
    root, out, paths, settings, expected = pin
    with pytest.raises(ValueError, match='do not match'):
        create(root, root / 'bad-pin', 'HEAD', paths, settings, '0' * 64)
    assert not (root / 'bad-pin').exists()
