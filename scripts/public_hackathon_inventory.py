"""Read-only public repository inventory for the two Innodata hackathon tracks.

Reads repository metadata/README through the configured gh CLI. It does not clone,
install, run peer code, read credentials, or infer that a public repo is a registered
entrant. Historical snapshots are retained and every new source is pinned by SHA.
"""
from __future__ import annotations

import base64
import concurrent.futures
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'work/hackathon-comparison-20261206'
SOURCES = WORK / 'snapshots'


def gh(path, *args):
    p = subprocess.run(['gh', 'api', path, *args], capture_output=True, text=True, timeout=45)
    if p.returncode:
        # gh errors contain request status, not authentication configuration.
        raise RuntimeError(p.stderr.strip()[:400])
    return json.loads(p.stdout)


def name_of(row):
    return row.get('full_name') or row.get('name') or row.get('repository')


def load_sources():
    metadata = json.loads((ROOT / 'work/competitor-discovery-20261205.json').read_text())
    query_receipts = []
    for pattern in ['github-overall-search-page*.json', 'github-coding-search-page*.json']:
        for f in sorted((ROOT / 'work').glob(pattern)):
            if not f.stat().st_size:
                continue
            d = json.loads(f.read_text())
            metadata.update({r['full_name']: r for r in d.get('items', [])})
            query_receipts.append({'file': str(f.relative_to(ROOT)), 'total_count': d.get('total_count'),
                                   'returned': len(d.get('items', [])), 'incomplete_results': d.get('incomplete_results')})
    f = ROOT / 'work/track2-review-20261205/candidate_metadata.json'
    if f.exists():
        metadata.update(json.loads(f.read_text()))
    snapshots = {}
    for directory in [ROOT / 'work/competitor-snapshots-20261205',
                      ROOT / 'work/track2-review-20261205/fresh', SOURCES]:
        if directory.exists():
            for f in directory.glob('*.json'):
                if f.name.endswith('.tree.json'):
                    continue
                try:
                    row = json.loads(f.read_text())
                    name = name_of(row)
                    if isinstance(name, str) and '/' in name:
                        row['source_receipt'] = str(f.relative_to(ROOT))
                        snapshots[name] = row
                except (ValueError, AttributeError):
                    continue
    return metadata, snapshots, query_receipts


def fetch(name, meta):
    result = {'name': name, 'full_name': name, 'url': 'https://github.com/' + name,
              'description': meta.get('description'), 'fork': meta.get('fork'),
              'retrieved_at_utc': datetime.now(timezone.utc).isoformat()}
    try:
        commit = gh('repos/' + name + '/commits/HEAD')
        result.update(sha=commit['sha'], committed_at=commit.get('commit', {}).get('committer', {}).get('date'))
        doc = gh('repos/' + name + '/readme', '--method', 'GET', '-f', 'ref=' + commit['sha'])
        result.update(readme_path=doc['path'], readme=base64.b64decode(doc.get('content', '')).decode('utf-8', 'replace'),
                      readme_error=None)
    except Exception as exc:
        result['readme_error'] = str(exc)
    f = SOURCES / (name.replace('/', '__') + '.json')
    f.write_text(json.dumps(result, indent=2) + '\n')
    result['source_receipt'] = str(f.relative_to(ROOT))
    return result


def classify(name, meta, source):
    body = source.get('readme') or ''
    text = '\n'.join([name, meta.get('description') or '', body])
    lower = text.lower()
    has_innodata = bool(re.search(r'\binnodata\b', lower))
    has_hackathon = 'hackathon' in lower or 'hack2skill' in lower
    coding = bool(re.search(r'(?:track|challenge)\s*[-:#]?\s*(?:0?1|one)\b|coding[ -]+task[ -]+factory', lower))
    visual = bool(re.search(r'(?:track|challenge)\s*[-:#]?\s*(?:0?2|two)\b|visual[ -]+task[ -]+factor|visual[ -]+reasoning|vision.language|\bvlm\b', lower))
    # Explicit self-declaration resolves mixed README background discussions.
    title_region = '\n'.join(body.splitlines()[:35]).lower()
    explicit_c = bool(re.search(r'(?:track|challenge)\s*[-:#]?\s*(?:0?1|one)\b', title_region))
    explicit_v = bool(re.search(r'(?:track|challenge)\s*[-:#]?\s*(?:0?2|two)\b', title_region))
    if explicit_c and not explicit_v:
        track = 'Track 1: coding'
    elif explicit_v and not explicit_c:
        track = 'Track 2: visual'
    elif coding and not visual:
        track = 'Track 1: coding'
    elif visual and not coding:
        track = 'Track 2: visual'
    elif coding and visual:
        track = 'Both or ambiguous'
    else:
        track = 'Unknown'
    signals = []
    if re.search(r'hack2skill\.com/event/innodata', lower):
        signals.append('Exact supplied event URL')
    if 'hack2skill' in lower and has_innodata:
        signals.append('Innodata + Hack2skill')
    if has_innodata and 'new delhi' in lower:
        signals.append('Innodata + New Delhi')
    if has_innodata and has_hackathon and '2026' in lower:
        signals.append('Innodata hackathon + 2026')
    if has_innodata and has_hackathon:
        association = 'Self-declared Innodata hackathon association'
    elif has_innodata and (coding or visual):
        association = 'Innodata + task-factory evidence; event unverified'
    elif coding or visual:
        association = 'Task-factory only; event unverified'
    elif has_innodata:
        association = 'Innodata keyword only; relevance unverified'
    else:
        association = 'No observed event association'
    if not body:
        association += '; README unavailable'
    candidate = bool((has_innodata and (has_hackathon or coding or visual)) or
                     (has_hackathon and (coding or visual)))
    return {'repository': name, 'url': 'https://github.com/' + name,
            'sha': source.get('sha'),
            'snapshot_url': 'https://github.com/' + name + '/tree/' + source['sha'] if source.get('sha') else None,
            'track_screen': track, 'event_association': association, 'event_signals': signals,
            'event_registration_verified': False, 'public_candidate': candidate,
            'readme_available': bool(body), 'fork': source.get('fork', meta.get('fork')),
            'source_receipt': source.get('source_receipt'), 'readme_path': source.get('readme_path'),
            'readme_error': source.get('readme_error'), 'readiness_score': None,
            'screening_note': 'Full README/metadata screen; not a quality, eligibility, registration or execution finding.'}


def main():
    SOURCES.mkdir(parents=True, exist_ok=True)
    metadata, snapshots, receipts = load_sources()
    need = [(n, m) for n, m in metadata.items() if not snapshots.get(n, {}).get('readme')]
    print(json.dumps({'union_repositories': len(metadata), 'cached_sources': len(snapshots), 'fetch_missing_or_unread': len(need)}), flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(fetch, n, m): n for n, m in need}
        for i, future in enumerate(concurrent.futures.as_completed(futures), 1):
            result = future.result()
            snapshots[result['name']] = result
            if i % 20 == 0 or i == len(need):
                print(json.dumps({'fetched': i, 'of': len(need)}), flush=True)
    rows = [classify(n, m, snapshots.get(n, {})) for n, m in sorted(metadata.items(), key=lambda x: x[0].lower())]
    manual_path = ROOT / 'evidence/hackathon-comparison-20261206/manual_screen.json'
    if manual_path.exists():
        manual = json.loads(manual_path.read_text())
        for row in rows:
            name = row['repository']
            if name in manual.get('exclude', {}):
                row['automatic_public_candidate'] = row['public_candidate']
                row['public_candidate'] = False
                row['manual_screen_reason'] = manual['exclude'][name]
            if name in manual.get('track', {}):
                row['automatic_track_screen'] = row['track_screen']
                row['track_screen'] = manual['track'][name]
                row['track_screen_method'] = 'Manual README/metadata scope review'
    counts = {'discovered_repository_names': len(rows), 'readable_readmes': sum(r['readme_available'] for r in rows),
              'public_event_candidates': sum(r['public_candidate'] for r in rows),
              'candidate_tracks': {t: sum(r['public_candidate'] and r['track_screen'] == t for r in rows)
                                   for t in ['Track 1: coding', 'Track 2: visual', 'Both tracks', 'Both or ambiguous', 'Unknown']}}
    output = {'as_of_client_date_ist': '2026-12-06', 'completed_at_utc': datetime.now(timezone.utc).isoformat(),
              'scope': 'Bounded public GitHub discovery plus full README screening; not all registered teams.',
              'counts': counts, 'fresh_query_receipts': receipts, 'rows': rows}
    (WORK / 'inventory.json').write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps(counts), flush=True)


if __name__ == '__main__':
    main()
