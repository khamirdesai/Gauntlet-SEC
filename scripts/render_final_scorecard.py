"""Render the versioned review judgments to Markdown and CSV; no model/judge scoring."""
from pathlib import Path
import csv,json
ROOT=Path(__file__).resolve().parents[1]
K=['working_25','validation_25','variation_20','engineering_15','impact_15']

def main():
 s=json.loads((ROOT/'docs/FINAL_SCORES.json').read_text());rows=s['rows'];deep=[r for r in rows if r['readiness_estimate']]
 def url(r,readiness=False):
  if readiness and r['repository']=='khamirdesai/Gauntlet-SEC':return '../README.md'
  sha=(r['readiness_estimate'].get('snapshot_sha') if readiness else None) or r['public_sha']
  return 'https://github.com/'+r['repository']+'/tree/'+sha
 fields=['repository','visibility_sha','visibility_total','readiness_sha',*K,'readiness_total','uncertainty_points','event_identity','current_head_sha','head_changed','readiness_evidence','metric_notes']
 with (ROOT/'docs/FINAL_SCORES.csv').open('w',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
  for row in rows:
   r=row['readiness_estimate'] or {};head=row['refresh']
   writer.writerow({'repository':row['repository'],'visibility_sha':row['public_sha'],'visibility_total':row['public_visibility_total'],
    'readiness_sha':r.get('snapshot_sha') or ('local-unpublished' if row['repository']=='khamirdesai/Gauntlet-SEC' else ''),
    **{k:r.get(k,'') for k in K},'readiness_total':r.get('total',''),'uncertainty_points':r.get('uncertainty_points',''),
    'event_identity':row['event_identity'],'current_head_sha':head.get('head_sha',''),'head_changed':head['status']=='changed',
    'readiness_evidence':r.get('evidence_level','Not deeply assessed; quality unknown'),
    'metric_notes':'Visibility=old pinned public-artifact checklist; readiness=separate subjective source-review estimate, not official judging'})
 lines=['# Final public-project score snapshot','',f"Reviewed 5 December 2026, IST. Owner: Khamir Desai. {len(rows)} screened repository candidates, including ours; {len(deep)} selected-source readiness assessments.",
  '', 'This is a final snapshot of this review, not an official scoreboard or an exhaustive list of registered teams. Readiness estimates use the supplied 25/25/20/15/15 weights and carry a judgmental ±10-point sensitivity band. They are not win probabilities or statistical confidence intervals. Competing projects were read, not executed; our local evidence has been executed.',
  '', 'Every screened candidate has a public-artifact **visibility** score. Only deeply inspected projects have a **readiness** estimate. Missing readiness means unknown, not zero. These metrics must not be ranked against one another.',
  '', '[All 155 CSV rows](FINAL_SCORES.csv) · [Machine-readable judgments and rationale](FINAL_SCORES.json) · [Original score history](COMPETITIVE_SCORECARD.md)',
  '', '## Selected-source readiness estimates','', 'Alphabetical rows. W = working /25, V = validation /25, M = variation /20, E = engineering /15, I = impact /15. Our row describes unpublished local changes; peer rows link their inspected commits.',
  '', '| Project / readiness snapshot | W | V | M | E | I | Total /100 (±10) |','|---|---:|---:|---:|---:|---:|---:|']
 for row in deep:
  r=row['readiness_estimate'];name='Gauntlet-SEC (local)' if row['repository']=='khamirdesai/Gauntlet-SEC' else row['repository']
  lines.append(f"| [{name}]({url(row,True)}) | "+' | '.join(str(r[k]) for k in K)+f" | **{r['total']}** |")
 lines+=['','## Changes and rationale','',s['v3_change'],
  '', 'Our 92 = 24 + 23 + 17 + 14 + 14. Working +1 reflects two clean-destination replays of the historical seven-plan generation/repair/funnel lane. Validation +2 reflects executed grader controls and traceability; engineering +1 reflects deterministic packaging and strict failure accounting. These are changes from the original 88 estimate, not points added for using more model names.',
  '', 'No variation bonus is awarded for 72 interface/collection rejections. The new 27-mutant ablation cohort has 15 security-assertion rejections, 2 other rejections and 10 survivors. It adds no new plausible requirement witnesses: 34/77 remains supported. The separate-verifier lane is calibrated separately and does not retroactively harden historical results.',
  '', '[Generation/repair replay](../evidence/factory-replay-final-20261205/README.md) · [Frozen ablation outcomes](../evidence/ablation-20261205/README.md) · [Harbor separate-verifier calibration](../evidence/separate-verifier-v4-20261205/README.md) · [Prior strengthening results](STRENGTHENING_RESULTS.md)',
  '', '### Selected assessment details','']
 for row in deep:
  r=row['readiness_estimate'];links=[]
  for path in r.get('inspected_paths',[]):
   link='../'+path if row['repository']=='khamirdesai/Gauntlet-SEC' else 'https://github.com/'+row['repository']+'/blob/'+(r.get('snapshot_sha') or row['public_sha'])+'/'+path
   links.append(f'[{path}]({link})')
  lines += ['**'+row['repository']+'** — '+r['assessment'],'','Checked: '+', '.join(links)+'.','']
 lines+=['## Repository freshness','',f"All 155 public HEADs were queried at {s['public_search_scope']['refresh_as_of_utc']}. 146 matched their discovery snapshots ; 9 had advanced. Existing visibility scores stay pinned to their original commits. Only explicitly reviewed new snapshots change readiness estimates. See the [HEAD receipt](../evidence/final-score-review-20261205/remote_heads.json).",'', '| Changed repository | Scored visibility SHA | Refreshed HEAD |','|---|---|---|']
 for row in rows:
  h=row['refresh']
  if h['status']=='changed':lines.append(f"| {row['repository']} | `{row['public_sha']}` | [{h['head_sha']}](https://github.com/{row['repository']}/tree/{h['head_sha']}) |")
 lines+=['','## All 155 public-artifact visibility scores','', 'These are evidence-navigation checklist points, not quality scores. A 100 does not certify a perfect implementation. Every snapshot is pinned; a low score means little visible evidence under this checklist, not demonstrated runtime failure. Readiness links may point to a newer explicitly reviewed commit.',
  '', '| Repository / visibility snapshot | Visibility /100 | Readiness /100 | Event identity |','|---|---:|---|---|']
 for row in rows:
  r=row['readiness_estimate'];estimate=str(r['total'])+' ±10' if r else 'Not deeply assessed'
  lines.append(f"| [{row['repository']}]({url(row)}) | {row['public_visibility_total']} | {estimate} | {row['event_identity']} |")
 lines+=['','## Limits','',*['- '+x for x in s['limits']]]
 (ROOT/'docs/FINAL_SCORECARD.md').write_text('\n'.join(lines)+'\n')
 print(f'Rendered {len(rows)} rows; {len(deep)} readiness estimates')
if __name__=='__main__':main()
