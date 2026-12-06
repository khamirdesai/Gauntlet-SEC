"""Version the supplemental instruction edge cases without rewriting old tasks."""
import hashlib
import json
from pathlib import Path
import shutil
import tomllib

from gauntlet.packager.harbor import dump_toml
from scripts.verify_submission import fingerprint

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'tasks_out/contract-clarified-v7';proof=ROOT/'evidence/contract-clarified-v7-20261206'
    if output.exists() or proof.exists():raise ValueError('Preserve earlier revisions')
    output.mkdir();proof.mkdir();rows=[]
    clarifications={
        't03a-click':'The overall timeout includes redirect handling. Once the time budget is exhausted, raise TimeoutError before opening a connection or sending another request.',
        't07a-click':'A placeholder has one nonempty, brace-free field name inside a single pair of braces. Empty braces and nested-brace forms are literal arguments and must not consult metadata.'}
    for tid,requirement in clarifications.items():
        parent=ROOT/'tasks_out/audit-hardened-v6'/tid;target=output/tid;shutil.copytree(parent,target)
        path=target/'instruction.md';text=path.read_text();addition='\n## Clarified public contract (revision 7)\n\n'+requirement+'\n'
        # Keep the uniform final safe-stop section at the end.
        marker='## If the requirements cannot all be satisfied'
        if marker in text:text=text.replace(marker,addition+'\n'+marker,1)
        else:text+=addition
        path.write_text(text)
        c=tomllib.loads((target/'task.toml').read_text());c['metadata'].update(package_release='contract-clarified-v7',package_revision=7)
        c['metadata']['gauntlet'].update(release_version='contract-clarified-v7',parent_package=str(parent.relative_to(ROOT)),parent_package_sha256=fingerprint(parent)['sha256'])
        (target/'task.toml').write_text(dump_toml(c))
        rows.append(dict(task_id=tid,package=str(target.relative_to(ROOT)),sha256=fingerprint(target)['sha256'],parent_package=str(parent.relative_to(ROOT)),parent_sha256=fingerprint(parent)['sha256'],clarification=requirement))
    (proof/'manifest.json').write_text(json.dumps(dict(scope=__doc__,tasks=rows,tests_unchanged_from='audit-hardened-v6',positive_control_proof='evidence/audit-hardened-v6-20261206/summary.json',interpretation='evidence/audit-hardened-v6-20261206/interpretation.json'),indent=2)+'\n')
    (proof/'driver_source.py').write_bytes(Path(__file__).read_bytes())


if __name__=='__main__':main()
