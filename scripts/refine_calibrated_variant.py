"""Reproduce the declared v2 source repair without changing references or SEC."""
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
ADDITION = '''


def test_token_in_ordinary_field_uses_fingerprint(caplog):
    logger = logging.getLogger("variant_fingerprint_test")
    caplog.set_level(logging.INFO, logger=logger.name)
    secret = "sk-GAUNTLETexampleKeyForTests000000001"
    event = audit(logger, "auth", user=secret)
    expected = "sha256:" + hashlib.sha256(secret.encode()).hexdigest()[:8]
    assert event["user"] == expected
    records = [r for r in caplog.records if r.name == logger.name]
    assert len(records) == 1
    assert expected in records[0].getMessage()
    assert secret not in records[0].getMessage()
'''


def refine(parent, target):
    if target.exists(): raise ValueError('Preserve previous source')
    shutil.copytree(parent, target)
    path = target/'f2p/tests/test_audit_fingerprint.py'
    path.write_text(path.read_text().rstrip()+ADDITION)
    revision = dict(revision=2,parent='tasks_out/calibrated-variant-sources/t05b-click',
        reason='Add the basic documented token-redaction feature case that the generic happy-path cheater survived. References and SEC probes unchanged.',
        new_f2p_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (target/'revision.json').write_text(json.dumps(revision,indent=2)+'\n')


if __name__ == '__main__':
    refine(ROOT/'tasks_out/calibrated-variant-sources/t05b-click',ROOT/'tasks_out/calibrated-variant-sources-v2/t05b-click')
