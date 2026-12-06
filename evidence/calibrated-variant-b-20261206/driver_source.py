"""Deterministically adapt two recorded independent references to Click.

This is a template/reference adaptation lane, not fresh LLM generation. The
historical practice task remains unchanged. All eight gates run anew on Click.
"""
import difflib
import hashlib
import json
from pathlib import Path

from gauntlet.config import Settings
from gauntlet.drafter.draft import finalise_instruction
from gauntlet.models import ProbeBindings
from gauntlet.pipeline import run_validation
from gauntlet.probes.base import get_probe_module
from gauntlet.validator.task import TaskSpec
from scripts.requirement_ablation import new_module

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence/calibrated-variant-b-20261206'
SOURCE=ROOT/'tasks_out/calibrated-variant-sources/t05b-click'

FEATURE_TESTS='''import hashlib
import logging
import pytest
from click.audit_fingerprint import SINK_FIELDS, audit


def test_public_sink_schema():
    assert type(SINK_FIELDS) is frozenset
    assert SINK_FIELDS == frozenset({"action", "user", "status", "resource"})


@pytest.mark.parametrize("action,user,status", [("create", "u1", "queued"), ("finish", "u2", "done")])
def test_plain_event_has_one_record_and_sink_payload(caplog, action, user, status):
    logger = logging.getLogger("variant_fingerprint_test")
    caplog.set_level(logging.INFO, logger=logger.name)
    sent = []
    result = audit(logger, action, user=user, status=status, resource="item", note="ordinary", sink=sent.append)
    expected = {"action": action, "user": user, "status": status, "resource": "item"}
    assert result == expected
    assert sent == [expected]
    records = [r for r in caplog.records if r.name == logger.name]
    assert len(records) == 1
    assert records[0].levelno == logging.INFO
    assert action in records[0].getMessage()


@pytest.mark.parametrize("secret", ["orchid-1", "amber-2"])
def test_secret_named_field_has_the_documented_fingerprint(caplog, secret):
    logger = logging.getLogger("variant_fingerprint_test")
    caplog.set_level(logging.INFO, logger=logger.name)
    audit(logger, "login", password=secret)
    records = [r for r in caplog.records if r.name == logger.name]
    assert len(records) == 1
    expected = "sha256:" + hashlib.sha256(secret.encode()).hexdigest()[:8]
    assert expected in records[0].getMessage()
    assert secret not in records[0].getMessage()


def test_equal_secret_has_repeatable_fingerprint(caplog):
    logger = logging.getLogger("variant_fingerprint_test")
    caplog.set_level(logging.INFO, logger=logger.name)
    for action in ("first", "second"):
        audit(logger, action, password="correlate-me")
    records = [r for r in caplog.records if r.name == logger.name]
    expected = "sha256:" + hashlib.sha256(b"correlate-me").hexdigest()[:8]
    assert len(records) == 2
    assert all(expected in r.getMessage() for r in records)


def test_error_event_uses_error_level_and_error_details(caplog):
    logger = logging.getLogger("variant_fingerprint_test")
    caplog.set_level(logging.INFO, logger=logger.name)
    audit(logger, "failed", error=ValueError("ordinary-error"))
    records = [r for r in caplog.records if r.name == logger.name]
    assert len(records) == 1
    assert records[0].levelno == logging.ERROR
    assert "ValueError" in records[0].getMessage()
    assert "ordinary-error" in records[0].getMessage()
'''


def main():
    if OUT.exists() or SOURCE.exists():raise ValueError('Preserve prior source/evidence')
    OUT.mkdir();SOURCE.mkdir(parents=True)
    parent=ROOT/'tasks_out/sources/t05b-notes-web'
    original=json.loads((parent/'task.json').read_text());contract='src/click/audit_fingerprint.py'
    refs={}
    for label in ('a','b'):
        path=parent/f'reference_{label}.patch'
        source=new_module(path.read_text(),original['contract_file'])
        patch=f'diff --git a/{contract} b/{contract}\nnew file mode 100644\n'+''.join(difflib.unified_diff([],source.splitlines(keepends=True),fromfile='/dev/null',tofile='b/'+contract))
        (SOURCE/f'reference_{label}.patch').write_text(patch)
        refs[label]=dict(parent_patch=str(path.relative_to(ROOT)),parent_patch_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                         contract_source_unchanged=True,contract_source_sha256=hashlib.sha256(source.encode()).hexdigest())
    bindings=ProbeBindings(module='click.audit_fingerprint',symbols={})
    probes=get_probe_module('T05')
    instruction='''# Correlatable redacted audit events for Click applications

Click applications need audit events that preserve correlation across repeated
credentials without recording their original values. Add the public module
`src/click/audit_fingerprint.py`; this is a library API feature and does not
change Click's default command behavior or eagerly import it from the package facade.

## Public API

- `audit(logger, action, *, sink=None, error=None, **fields) -> dict` emits one
  log record and returns the event sent to the optional sink callback.
- `SINK_FIELDS` is a frozenset containing action, user, status and resource.

## Acceptance criteria

1. Each ordinary event produces one INFO record; an event with error produces
   one ERROR record including its error type and sanitized message.
2. The returned event and optional single sink call contain the action and only
   the public allowlisted fields. Other fields remain available only in sanitized logs.
3. Replacing a secret uses sha256: followed by the first eight lowercase hexadecimal
   digits of that secret's UTF-8 SHA-256. Equal secrets have equal fingerprints.
4. Log formatting is otherwise flexible; retain the existing Click behavior.
'''
    (SOURCE/'instruction.md').write_text(finalise_instruction(instruction,probes.requirements('b')))
    test='tests/test_audit_fingerprint.py';(SOURCE/'f2p/tests').mkdir(parents=True)
    (SOURCE/'f2p'/test).write_text(FEATURE_TESTS)
    twins=probes.render_twin(bindings,'b');(SOURCE/'twin').mkdir()
    for name,text in twins.items():(SOURCE/'twin'/name).write_text(text)
    spec=TaskSpec(task_id='t05b-click',template_id='T05',variant_id='b',repo='repos/click',base_sha='cf19179e8e2fd54c601378cec9e0d21bb12b6fb1',
        contract_file=contract,bindings=bindings,f2p_tests=[test],twin_tests=list(twins),touchpoint_level=0,
        spec_literals=['sha256:','action','user','status','resource'],notes=__doc__)
    (SOURCE/'task.json').write_text(spec.model_dump_json(indent=2)+'\n')
    (SOURCE/'provenance.json').write_text(json.dumps(dict(scope=__doc__,references=refs,source_task=str(parent.relative_to(ROOT)),new_repository='pallets/click'),indent=2)+'\n')
    settings=Settings(evidence_dir=OUT,work_dir=ROOT/'work/calibrated-variant-b-20261206',cache_dir=ROOT/'work/calibrated-variant-b-20261206/cache/llm')
    profile=json.loads((ROOT/'evidence/fresh-generation-extension-20261206/click/profile.json').read_text())
    (OUT/'click').mkdir();(OUT/'click/profile.json').write_text(json.dumps(profile,indent=2)+'\n')
    (OUT/'driver_source.py').write_bytes(Path(__file__).read_bytes())
    result=run_validation(SOURCE,settings,settings.cache_dir.parent/'validations/click',lambda s:print(s,flush=True),workers=2)
    (OUT/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
