"""Publish byte-identical selected-task artifacts and recorded controls for the browser workbench."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/prototype'
NAMES = {'t01':'Artifact loader','t02':'User templates','t03':'URL import','t04':'Archive paths',
         't05':'Audit logging','t06':'Plugin install','t07':'Automation hooks','t08':'Tool registry','t09':'Destructive CLI'}


def main():
    manifest = json.loads((ROOT / 'submission/final_enhanced_task_manifest.json').read_text())
    catalog = {'version':'judge-workbench-v2-20261208','scope':'Recorded selection-v7; no new execution',
               'baseline_commit':manifest['baseline_commit'],'tasks':[]}
    for task in manifest['tasks']:
        tid = task['task_id']
        artifacts = []
        sources = {'instruction.md':ROOT / task['source_package'] / 'instruction.md',
                   'task.toml':ROOT / task['source_package'] / 'task.toml'}
        for mode in ['nop','oracle']:
            p = ROOT / f'evidence/enhanced-selection-v7-20261206/{mode}/{tid}/results.json'
            results = json.loads(p.read_text())
            expected_id = 't09a-click' if tid == 't09a-click-v2' else tid
            assert results['task_id'] == expected_id and results['report_found']
            if mode == 'oracle':
                assert not results['collect_errors']
            assert results['rewards']['reward'] == (0 if mode == 'nop' else 1)
            assert results['suites']['P2P']['passed'] == 2434
            sources[f'{mode}-results.json'] = p
        for name, path in sources.items():
            raw = path.read_bytes()
            served_name = name + '.txt' if name == 'instruction.md' else name
            dest = OUT / 'artifacts' / tid / served_name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
            artifacts.append({'name':name,'url':f'artifacts/{tid}/{served_name}',
                'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),
                'source':str(path.relative_to(ROOT))})
        name = ('Audit logging: stable fingerprints' if tid == 't05b-click' else
                'Audit logging: redaction' if tid == 't05a-click' else NAMES[tid[:3]])
        catalog['tasks'].append({**task,'name':name,'artifacts':artifacts})
    (OUT / 'catalog.json').write_text(json.dumps(catalog, indent=2)+'\n')
    print(f"Published {len(catalog['tasks'])} tasks and {sum(len(t['artifacts']) for t in catalog['tasks'])} byte-identical artifacts.")


if __name__ == '__main__':
    main()
