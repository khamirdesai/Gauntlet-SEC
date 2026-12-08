"""Export complete, unchanged Harbor packages plus key-file previews for browser inspection."""
from pathlib import Path
import gzip
import hashlib
import io
import json
import tarfile

from scripts.verify_submission import fingerprint

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/prototype'
PREVIEW=['instruction.md','task.toml','environment/Dockerfile','tests/test.sh','solution/solve.sh','solution/reference.patch','tests/fail_to_pass.json','tests/pass_to_pass.json']


def main():
 catalog=json.loads((OUT/'catalog.json').read_text())
 result={'version':'package-workspace-v1-20261208','scope':'Complete archived task bytes; browser inspection, byte checks and downloads only. No fresh task generation or Docker execution.','baseline_commit':catalog['baseline_commit'],'tasks':[]}
 total=0
 for task in catalog['tasks']:
  tid=task['task_id'];src=ROOT/task['source_package'];entries=[]
  assert fingerprint(src)['sha256']==task['sha256'],f'Archived package changed: {tid}'
  for p in sorted(src.rglob('*')):
   assert not p.is_symlink(),p
   if not p.is_file():continue
   relative=str(p.relative_to(src));raw=p.read_bytes()
   entries.append({'path':relative,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'executable':bool(p.stat().st_mode&0o111)})
  assert set(PREVIEW).issubset({e['path'] for e in entries})
  archive=io.BytesIO()
  with gzip.GzipFile(fileobj=archive,mode='wb',mtime=0,filename='') as zipped:
   with tarfile.open(fileobj=zipped,mode='w',format=tarfile.PAX_FORMAT) as tar:
    for entry in entries:
     raw=(src/entry['path']).read_bytes();info=tarfile.TarInfo(tid+'/'+entry['path']);info.size=len(raw);info.mode=(src/entry['path']).stat().st_mode&0o777;info.mtime=0;tar.addfile(info,io.BytesIO(raw))
  bundle=archive.getvalue();dest=OUT/'bundles'/(tid+'.tar.gz');dest.parent.mkdir(exist_ok=True);dest.write_bytes(bundle)
  previews=[]
  for path in PREVIEW:
   raw=(src/path).read_bytes();preview=OUT/'package-files'/tid/(path+'.txt');preview.parent.mkdir(parents=True,exist_ok=True);preview.write_bytes(raw)
   previews.append({'path':path,'url':str(preview.relative_to(OUT)),'source':str((src/path).relative_to(ROOT)),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
  # Re-open each archive and check every component against its original source bytes.
  with tarfile.open(fileobj=io.BytesIO(bundle),mode='r:gz') as tar:
   assert len(tar.getmembers())==len(entries)
   for entry in entries:assert tar.extractfile(tid+'/'+entry['path']).read()==(src/entry['path']).read_bytes()
  result['tasks'].append({'task_id':tid,'name':task['name'],'source_package':task['source_package'],'canonical_package_sha256':task['sha256'],'files':entries,'file_count':len(entries),'source_bytes':sum(x['bytes'] for x in entries),'previews':previews,'bundle':{'url':'bundles/'+tid+'.tar.gz','bytes':len(bundle),'sha256':hashlib.sha256(bundle).hexdigest()},'counts':task['counts']})
  total+=len(bundle)
 (OUT/'packages.json').write_text(json.dumps(result,indent=2)+'\n')
 print('Exported',len(result['tasks']),'complete packages;',total,'compressed bytes. Every archived file checked against source.')

if __name__=='__main__':main()
