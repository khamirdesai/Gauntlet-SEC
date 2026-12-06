"""Package the admitted deterministic variant and build a ten-task selection.

The new selection retains seven v4 packages, replaces two with the audit-hardened
v6 revisions, and adds one validated logging variant. Historical selections stay intact.
"""
import hashlib
import json
from pathlib import Path
import shutil
import tomllib

from gauntlet.config import Settings
from gauntlet.hardening.leakcheck import check_static
from gauntlet.packager.harbor import adapter_for,build_package,dump_toml
from scripts.build_pristine_release import restore_command
from scripts.verify_submission import fingerprint

ROOT=Path(__file__).resolve().parents[1]


def main():
    out=ROOT/'tasks_out/calibrated-variant-v6';selection=ROOT/'tasks_out/selection-v6';manifest=ROOT/'submission/enhanced_task_manifest.json'
    if out.exists() or selection.exists() or manifest.exists():raise ValueError('Preserve earlier releases')
    evidence=ROOT/'evidence/calibrated-variant-b-v2-20261206'
    gate=json.loads((evidence/'summary.json').read_text());assert gate['ship'] and not gate['failing']
    settings=Settings(evidence_dir=evidence,work_dir=ROOT/'work/package-validated-extension-20261206')
    source=ROOT/'tasks_out/calibrated-variant-sources-v2/t05b-click'
    pkg=build_package(source,settings.work_dir/'t05b-click',settings)
    target=adapter_for().write(pkg,out)
    original=json.loads((ROOT/'submission/pristine_task_manifest.json').read_text())
    config_path=target/'task.toml';c=tomllib.loads(config_path.read_text());g=c['metadata']['gauntlet']
    old='RUN /opt/gauntlet/squash.sh /repo > /opt/gauntlet/base-commit && chown -R agent:agent /repo\n'
    docker=target/'environment/Dockerfile';assert docker.read_text().count(old)==1
    docker.write_text(docker.read_text().replace(old,restore_command(original['upstream_tree'])))
    shutil.copy2(ROOT/'tasks_out/final-v4/t05a-click/environment/upstream.pack',target/'environment/upstream.pack')
    vpath=target/'tests/gauntlet/manifest.json';v=json.loads(vpath.read_text());v['base_commit']=original['baseline_commit'];vpath.write_text(json.dumps(v,indent=1,sort_keys=True)+'\n')
    c['metadata'].update(package_release='calibrated-variant-v6',package_revision=6)
    g.update(release_version='calibrated-variant-v6',squashed_commit=original['baseline_commit'],git_head_mode='exact-upstream-shallow',upstream_pack_sha256=original['upstream_pack_sha256'])
    for p in (target/'tests').rglob('*'):
        if p.is_file():g['checksums']['tests'][p.relative_to(target/'tests').as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
    config_path.write_text(dump_toml(c))
    leak=check_static(target,pkg.info);assert leak.static_ok,leak.problems
    selection.mkdir();rows=[]
    for item in original['tasks']+[dict(task_id='t05b-click')]:
        tid=item['task_id']
        if tid=='t05b-click':canonical=target
        elif tid in ('t03a-click','t07a-click'):canonical=ROOT/'tasks_out/audit-hardened-v6'/tid
        else:canonical=ROOT/item['package']
        link=selection/tid;link.symlink_to(Path('..')/canonical.parent.name/canonical.name)
        config=tomllib.loads((canonical/'task.toml').read_text())['metadata']['gauntlet']
        rows.append(dict(task_id=tid,package=str(link.relative_to(ROOT)),source_package=str(canonical.relative_to(ROOT)),
            sha256=fingerprint(canonical)['sha256'],release_version=config['release_version'],counts=config['counts']))
    result=dict(submission_owner='Khamir Desai',team_name='Gauntlet-SEC',team_member='Daksh Rathod',
        selection_version='enhanced-selection-v6',dataset=str(selection.relative_to(ROOT)),task_count=len(rows),
        baseline_commit=original['baseline_commit'],upstream_tree=original['upstream_tree'],upstream_pack_sha256=original['upstream_pack_sha256'],
        parent_manifest='submission/pristine_task_manifest.json',tasks=rows,
        scope=__doc__,calibration_status='Requires separate fresh Harbor calibration before promotion')
    manifest.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(tasks=len(rows),static_leak_check='pass')))


if __name__=='__main__':main()
