"""Regression checks for evidence binding, without Docker or model calls."""
import copy
import json
from pathlib import Path
import tomllib

import pytest

from scripts.refine_calibrated_variant import refine
from scripts.verify_enhanced_selection import ROOT, verify_control
from scripts.verify_submission import AuditError, fingerprint


def control_fixture():
    manifest=json.loads((ROOT/'submission/final_enhanced_task_manifest.json').read_text())
    item=manifest['tasks'][0]
    records=json.loads((ROOT/'evidence/enhanced-selection-v7-20261206/summary.json').read_text())['records']
    record=next(r for r in records if r['task_id']==item['task_id'])
    g=tomllib.loads((ROOT/item['package']/'task.toml').read_text())['metadata']['gauntlet']
    return item,record,g


def test_control_rejects_package_substitution():
    item,record,g=control_fixture();verify_control(ROOT,item,record,g)
    forged=copy.deepcopy(item);forged['package']='tasks_out/final-v4/t02a-click'
    with pytest.raises(AuditError,match='hash mismatch'):verify_control(ROOT,forged,record,g)


def test_control_rejects_altered_raw_evidence_digest():
    item,record,g=control_fixture();forged=copy.deepcopy(record)
    forged['oracle']['proof_sha256']='0'*64
    with pytest.raises(AuditError,match='evidence changed'):verify_control(ROOT,item,forged,g)


def test_declared_variant_repair_reproduces_frozen_source(tmp_path):
    target=tmp_path/'reproduced';refine(ROOT/'tasks_out/calibrated-variant-sources/t05b-click',target)
    assert fingerprint(target)==fingerprint(ROOT/'tasks_out/calibrated-variant-sources-v2/t05b-click')
    with pytest.raises(ValueError,match='Preserve'):refine(ROOT/'tasks_out/calibrated-variant-sources/t05b-click',target)
