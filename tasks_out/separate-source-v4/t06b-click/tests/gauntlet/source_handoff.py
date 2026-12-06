"""Optional v1 source-patch handoff to Harbor's separate verifier environment.
This prevents reuse of agent filesystem state; candidate Python still runs within pytest.
"""
from pathlib import Path
import json
import re
import subprocess

class PatchPolicyError(ValueError):
    pass


def inspect_patch(text: str, allowed: set[str], source_roots: tuple[str, ...] = ()) -> list[str]:
    if not text.strip():return []
    if len(text.encode())>2_000_000:raise PatchPolicyError('Patch exceeds two megabytes')
    paths=[];current=None;headers=set()
    for line in text.splitlines():
        if line.startswith('diff --git '):
            if current is not None and headers!={'old','new'}:raise PatchPolicyError('Incomplete file headers')
            m=re.fullmatch(r'diff --git a/([^\s]+) b/([^\s]+)',line)
            if not m or m[1]!=m[2]:raise PatchPolicyError('Only same-path text diffs are accepted')
            current=m[1];headers=set()
            p=Path(current)
            in_source=any(current.startswith(root.rstrip('/')+'/') and current.endswith('.py') for root in source_roots)
            if p.name in {'conftest.py','sitecustomize.py','usercustomize.py'}:raise PatchPolicyError('Test and startup configuration is not source handoff data')
            if p.is_absolute() or '..' in p.parts or '\\' in current or not (current in allowed or in_source):
                raise PatchPolicyError('Path is outside task source policy')
            if current in paths:raise PatchPolicyError('Duplicate file diff')
            paths.append(current)
        elif line.startswith(('--- ','+++ ')):
            if current is None:raise PatchPolicyError('Missing diff header')
            old=line.startswith('--- ');value=line[4:];expected=('a/' if old else 'b/')+current
            if value not in (expected,'/dev/null'):raise PatchPolicyError('File header disagrees with source path')
            kind='old' if old else 'new'
            if kind in headers:raise PatchPolicyError('Duplicate file header')
            headers.add(kind)
        elif line.startswith(('rename ','copy ','GIT binary patch','Binary files ')):
            raise PatchPolicyError('Only ordinary text file edits are accepted')
        elif re.match(r'(new file|deleted file|old|new) mode ',line):
            if line.rsplit(' ',1)[-1] not in ('100644','100755'):raise PatchPolicyError('Non-regular file mode')
    if not paths or headers!={'old','new'}:raise PatchPolicyError('No complete text file diffs')
    return paths


def apply_candidate(repo: Path, patch: Path, policy: Path):
    config=json.loads(policy.read_text())
    allowed=set(config if isinstance(config,list) else config['allowed_paths'])
    roots=tuple(config.get('source_roots',[])) if isinstance(config,dict) else ()
    text=patch.read_text()
    paths=inspect_patch(text,allowed,roots)
    for name in paths:
        target=repo/name
        if target.is_symlink() or any(p.is_symlink() for p in target.parents if p!=repo):
            raise PatchPolicyError('Symlink source paths are not accepted')
    if paths:
        for extra in (['--check'],[]):
            p=subprocess.run(['/usr/bin/git','-c','safe.directory=*','-C',str(repo),'apply','--whitespace=nowarn',*extra,str(patch)],capture_output=True)
            if p.returncode:raise PatchPolicyError('Candidate patch does not apply to clean baseline')
    return paths

if __name__=='__main__':
    import sys
    try:
        result=apply_candidate(Path('/repo'),Path('/tmp/gauntlet-candidate.patch'),Path('/tests/gauntlet/source-paths.json'))
        print(json.dumps({'applied_source_paths':result}))
    except PatchPolicyError as exc:
        print(str(exc),file=sys.stderr);raise SystemExit(3)
