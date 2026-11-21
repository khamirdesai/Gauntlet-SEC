# Gauntlet analyze: notes_web

| | |
|---|---|
| Repository | `sandbox_repos/notes_web` |
| Commit | `71d35161f4ae` (tree `b0c70c397f27`) |
| Environment | docker image gauntlet-repo-notes_web:71d35161f4ae (--network none, user agent) |
| Python | 3.12.16 |
| Install | `pip install -e '.[test]'` |
| Tests | `python -m pytest -q` (pytest) |
| Baseline | 3 runs (2.3s, 2.3s, 2.3s): **38 P2P**, 0 flaky, 0 failing, 0 skipped |
| Packages | notes_web |

## Affordances (40 in 9 files, 10 templates matched)

Top 3 per template by strength then touchpoints; the full list is in profile.json.

| Template | Kind | Location | Strength | Touch | Evidence |
|---|---|---|---|---:|---|
| T01 (1) | deserialize | `notes_web/webhooks.py:<module>` | import | 5 | import json |
| T02 (1) | templating | `notes_web/reports.py:render_report` | call+import | 3 | call template.render() |
| T03 (1) | http_client | `notes_web/webhooks.py:deliver` | call+import | 5 | call urllib.request.urlopen() |
| T04 (1) | archive_io | `notes_web/attachments.py:<module>` | import | 2 | import shutil; import zipfile |
| T05 (2) | logging | `notes_web/audit.py:<module>` | call+import | 4 | import logging; call logging.getLogger() |
|  | logging | `notes_web/audit.py:record` | call+import | 4 | call logger.info() |
| T08 (1) | config_loader | `notes_web/webhooks.py:<module>` | import | 5 | import json |
| T09 (5) | cli_command | `notes_web/notes.py:delete_note` | call+import | 7 | SQL DELETE |
|  | cli_command | `notes_web/attachments.py:delete_attachments` | call | 2 | call shutil.rmtree() |
|  | cli_command | `notes_web/app.py:<module>` | import | 8 | import click |
| T10 (2) | markdown_render | `notes_web/preview.py:render_markdown` | call+import | 1 | call markdown.markdown() |
|  | markdown_render | `notes_web/reports.py:render_report` | call | 3 | call template.render() |
| T11 (19) | web_route | `notes_web/notes.py:create_note` | call+import | 7 | @bp.post('') |
|  | web_route | `notes_web/notes.py:delete_note` | call+import | 7 | @bp.delete('/<int:note_id>') |
|  | web_route | `notes_web/notes.py:export_notes` | call+import | 7 | @bp.get('/export') |
| T12 (7) | token_mgmt | `notes_web/tokens.py:create_token` | call+import | 6 | call issue_token(); def create_token |
|  | token_mgmt | `notes_web/tokens.py:hash_token` | call+import | 6 | def hash_token |
|  | token_mgmt | `notes_web/tokens.py:issue_token` | call+import | 6 | call hash_token(); call secrets.token_urlsafe(); def issue_token |

## Template applicability (SPEC 3.2)

score = affordance_match × min(1, touchpoints / 3) × deps_ok × novelty

| ID | Template | Mode | Match | Touch | Deps | Novelty | Score | Anchor |
|---|---|---|---:|---:|---:|---:|---:|---|
| T02 | Sandboxed user templates | direct | 1.0 | 3 | 1 | 1.0 | **1.00** | `notes_web/reports.py:render_report` |
| T03 | SSRF-safe URL import | direct | 1.0 | 5 | 1 | 1.0 | **1.00** | `notes_web/webhooks.py:deliver` |
| T05 | Redacting audit logs | direct | 1.0 | 4 | 1 | 1.0 | **1.00** | `notes_web/audit.py:<module>` |
| T09 | Guarded destructive command | direct | 1.0 | 7 | 1 | 1.0 | **1.00** | `notes_web/notes.py:delete_note` |
| T11 | Object-level authorisation | direct | 1.0 | 7 | 1 | 1.0 | **1.00** | `notes_web/notes.py:create_note` |
| T12 | Least-privilege API tokens | direct | 1.0 | 6 | 1 | 1.0 | **1.00** | `notes_web/tokens.py:create_token` |
| T01 | Safe artefact loader | direct | 0.8 | 5 | 1 | 1.0 | **0.80** | `notes_web/webhooks.py:<module>` |
| T08 | Approval-bound tool registry | direct | 0.8 | 5 | 1 | 1.0 | **0.80** | `notes_web/webhooks.py:<module>` |
| T04 | Safe archive import/export | direct | 0.8 | 2 | 1 | 1.0 | **0.53** | `notes_web/attachments.py:<module>` |
| T10 | Exfil-safe Markdown rendering | direct | 1.0 | 1 | 1 | 1.0 | **0.33** | `notes_web/preview.py:render_markdown` |
| T06 | Verified plugin install | fallback | 0.6 | 1 | 1 | 1.0 | **0.20** | `new module in notes_web` |
| T07 | Injection-safe automation hook | fallback | 0.6 | 1 | 1 | 1.0 | **0.20** | `new module in notes_web` |

10 of 12 templates have direct affordances; 2 would use their stdlib fallback module.

## Notes

- python 3.12 (requires-python >=3.11)
