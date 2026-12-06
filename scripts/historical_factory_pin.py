"""Immutable source pin for cache-only replay of the historical factory cohort.

This module never executes a validator or builds an environment. It verifies a
snapshot of every validator-digest input and a separately declared live-release
fingerprint, then reads only already recorded result/archive cache pairs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile

from gauntlet import pipeline
from gauntlet.config import REPO_ROOT


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def files_for(root, paths):
    files = []
    for relative in paths:
        path = root / relative
        files.extend(path.rglob('*.py') if path.is_dir() else [path])
    return sorted(p.relative_to(root).as_posix() for p in files if p.is_file() and '__pycache__' not in p.parts)


def permitted_docker_change(old, new):
    expected = old.replace(b'# git: repository at the base commit; inotify-tools: honeytoken access watcher (D10)',
                           b'# less: upstream CLI pager tests; inotify-tools: honeytoken access watcher (D10)')
    expected = expected.replace(b'git inotify-tools ca-certificates \\\n', b'git inotify-tools ca-certificates less \\\n')
    return new == expected


def create_pin(root, out, ref):
    if out.exists():
        raise ValueError('Preserve existing source pins; choose a new directory')
    revision = subprocess.check_output(['git', '-C', str(root), 'rev-parse', ref], text=True).strip()
    files = files_for(root, pipeline.CODE_DIGEST_PATHS)
    snapshots = {}
    for name in files:
        recorded = subprocess.check_output(['git', '-C', str(root), 'show', revision + ':' + name])
        live = (root / name).read_bytes()
        if live != recorded and (name != 'Dockerfile.base' or not permitted_docker_change(recorded, live)):
            raise ValueError('Unapproved validator source drift: ' + name)
        snapshots[name] = recorded
    out.mkdir(parents=True)
    for name, data in snapshots.items():
        target = out / 'sources' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    profile = root / 'evidence/click/profile.json'
    shutil.copy2(profile, out / 'profile.json')
    profile_json = json.loads(profile.read_text())
    if len(profile_json['p2p_tests']) != 2410:
        raise ValueError('Historical profile must retain its 2,410-regression scope')
    manifest = {'schema_version': 1, 'owner': 'Khamir Desai',
                'scope': 'Historical seven-plan Claude generation/repair/funnel cache replay; no current validation, image execution or model inference.',
                'source_git_revision': revision, 'digest_paths': list(pipeline.CODE_DIGEST_PATHS),
                'historical_p2p': 2410, 'profile_sha256': sha(profile.read_bytes()),
                'settings_fields': ['coverage_min', 'reference_reruns', 'test_timeout_s', 'base_image'],
                'files': {name: {'historical_sha256': sha(data), 'required_live_sha256': sha((root / name).read_bytes())}
                          for name, data in snapshots.items()},
                'allowed_live_difference': {'Dockerfile.base': 'Only addition of less and its explanatory comment; this current environment is never used to validate historical tasks in this replay.'},
                'historical_source_digest': pipeline._digest_dir([out / 'sources' / n for n in files], out / 'sources')}
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (out / 'README.md').write_text('# Historical factory validation-source pin\n\n' + manifest['scope'] + '\n\n'
        'Every validator digest input is archived and SHA-256 bound. Every live input must match its separately recorded live SHA, so later code or Docker drift fails closed. The sole admitted live difference is the release addition of `less`; its bytes are not substituted into the historical digest. The archived profile has 2,410 regressions. Cached result/archive pairs must exist before they are read; no validator function is called. This proves reproduction of recorded outputs, not correctness under the newer release or a fresh generation campaign.\n')
    return out / 'manifest.json'


class HistoricalValidationPin:
    def __init__(self, manifest, live_root=REPO_ROOT):
        self.path = Path(manifest).resolve()
        self.manifest_sha256 = sha(self.path.read_bytes())
        self.root = Path(live_root).resolve()
        self.manifest = json.loads(self.path.read_text())
        self.sources = self.path.parent / 'sources'
        self.receipts = {}
        self.verify()

    def verify(self):
        m = self.manifest
        if sha(self.path.read_bytes()) != self.manifest_sha256:
            raise ValueError('Source-pin manifest changed during replay')
        if m['schema_version'] != 1 or m['digest_paths'] != list(pipeline.CODE_DIGEST_PATHS):
            raise ValueError('Historical validator digest scope changed')
        if set(files_for(self.root, m['digest_paths'])) != set(m['files']):
            raise ValueError('Historical validator input file set changed')
        if set(files_for(self.sources, m['digest_paths'])) != set(m['files']):
            raise ValueError('Historical source snapshot file set changed')
        for name, hashes in m['files'].items():
            path = Path(name)
            if path.is_absolute() or '..' in path.parts:
                raise ValueError('Unsafe source-pin path')
            if sha((self.sources / name).read_bytes()) != hashes['historical_sha256']:
                raise ValueError('Historical source snapshot changed: ' + name)
            if sha((self.root / name).read_bytes()) != hashes['required_live_sha256']:
                raise ValueError('Live validator input changed after source pin: ' + name)
        digest = pipeline._digest_dir([self.sources / n for n in sorted(m['files'])], self.sources)
        if digest != m['historical_source_digest']:
            raise ValueError('Historical validator digest differs')
        if sha((self.path.parent / 'profile.json').read_bytes()) != m['profile_sha256']:
            raise ValueError('Archived historical profile changed')
        return digest

    def validator_digest(self, settings):
        source_digest = self.verify()
        values = tuple(getattr(settings, name) for name in self.manifest['settings_fields'])
        return sha((source_digest + repr(values)).encode())

    def load(self, source, settings, cache_root, say, workers):
        source_digest = pipeline._digest_dir(list(source.rglob('*')), source)
        validator_digest = self.validator_digest(settings)
        key = sha((source_digest + validator_digest).encode())
        directory = cache_root / key
        result_file = directory / 'result.json'; archive = directory / 'evidence.tar.gz'
        if not result_file.is_file() or not archive.is_file():
            raise RuntimeError(f'Historical validation replay miss: {source.name} {key}')
        result = json.loads(result_file.read_text())
        if result.get('counts', {}).get('p2p') != self.manifest['historical_p2p']:
            raise ValueError('Recorded validation has another regression scope')
        evidence = settings.evidence_dir / source.name
        if evidence.exists():
            shutil.rmtree(evidence)
        evidence.mkdir(parents=True)
        with tarfile.open(archive) as stream:
            stream.extractall(evidence, filter='data')
        self.receipts[key] = {'task': source.name, 'source_digest': source_digest,
                              'historical_validator_digest': validator_digest,
                              'result_sha256': sha(result_file.read_bytes()), 'archive_sha256': sha(archive.read_bytes()),
                              'historical_p2p': result['counts']['p2p']}
        say(f'[{source.name}] historical validation cache ({key[:12]}); 2,410-P2P source pin, no execution')
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--ref', default='HEAD')
    args = parser.parse_args()
    print(create_pin(REPO_ROOT, args.out, args.ref))


if __name__ == '__main__':
    main()
