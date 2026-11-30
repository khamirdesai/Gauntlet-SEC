# Gauntlet analyze: click

| | |
|---|---|
| Repository | `repos/click` |
| Commit | `cf19179e8e2f` (tree `df31833cf09e`) |
| Environment | docker image gauntlet-repo-click:cf19179e8e2f (--network none, user agent) |
| Python | 3.12.16 |
| Install | `pip install -e . && pip install --group tests` |
| Tests | `python -m pytest -q` (pytest) |
| Baseline | 3 runs (2.4s, 2.4s, 2.4s): **2410 P2P**, 0 flaky, 24 failing, 25 skipped |
| Packages | click |

## Affordances (97 in 16 files, 7 templates matched)

Top 3 per template by strength then touchpoints; the full list is in profile.json.

| Template | Kind | Location | Strength | Touch | Evidence |
|---|---|---|---|---:|---|
| T02 (39) | templating | `src/click/types.py:BoolParamType.convert` | call | 7 | call gettext.gettext().format() |
|  | templating | `src/click/types.py:Choice.__repr__` | call | 7 | call gettext.gettext().format() |
|  | templating | `src/click/types.py:Choice.get_invalid_choice_message` | call | 7 | call gettext.ngettext().format() |
| T03 (1) | http_client | `src/click/_termui_impl.py:open_url._unquote_file` | import | 4 | import urllib.parse |
| T04 (6) | archive_io | `src/click/_termui_impl.py:Editor.get_editor` | import | 4 | import shutil |
|  | archive_io | `src/click/_termui_impl.py:ProgressBar.render_progress` | import | 4 | import shutil |
|  | archive_io | `src/click/_termui_impl.py:_resolve_pager_command` | import | 4 | import shutil |
| T06 (7) | plugin_registry | `src/click/_termui_impl.py:Editor.edit_files` | import | 4 | import subprocess |
|  | plugin_registry | `src/click/_termui_impl.py:_pipepager` | import | 4 | import subprocess |
|  | plugin_registry | `src/click/_termui_impl.py:_tempfilepager` | import | 4 | import subprocess |
| T07 (11) | subprocess | `src/click/shell_completion.py:BashComplete._check_version` | call+import | 4 | import subprocess; call subprocess.run() |
|  | subprocess | `src/click/_termui_impl.py:Editor.edit_files` | import | 4 | import subprocess |
|  | subprocess | `src/click/_termui_impl.py:_pipepager` | import | 4 | import subprocess |
| T09 (30) | cli_command | `src/click/_termui_impl.py:Editor.edit` | call+import | 4 | call os.unlink() |
|  | cli_command | `src/click/_termui_impl.py:_tempfilepager` | call+import | 4 | call os.unlink() |
|  | cli_command | `src/click/testing.py:CliRunner.isolated_filesystem` | call+import | 5 | call shutil.rmtree() |
| T12 (3) | token_mgmt | `src/click/core.py:Group.resolve_command` | call | 12 | call ctx.token_normalize_func() |
|  | token_mgmt | `src/click/types.py:Choice.normalize_choice` | call | 7 | call ctx.token_normalize_func() |
|  | token_mgmt | `src/click/parser.py:_normalize_opt` | call | 6 | call ctx.token_normalize_func() |

Failing at baseline (excluded from P2P): `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test0- less ]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test0- less]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test0-less]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test1- less ]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test1- less]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test1-less]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test2- less ]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test2- less]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test2-less]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test3- less ]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test3- less]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test3-less]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test4- less ]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test4- less]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test4-less]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test7- less ]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test7- less]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test7-less]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test8- less ]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test8- less]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test8-less]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test9- less ]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test9- less]`, `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test9-less]`

## Template applicability (SPEC 3.2)

score = affordance_match × min(1, touchpoints / 3) × deps_ok × novelty

| ID | Template | Mode | Match | Touch | Deps | Novelty | Score | Anchor |
|---|---|---|---:|---:|---:|---:|---:|---|
| T02 | Sandboxed user templates | direct | 1.0 | 7 | 1 | 1.0 | **1.00** | `src/click/types.py:BoolParamType.convert` |
| T07 | Injection-safe automation hook | direct | 1.0 | 4 | 1 | 1.0 | **1.00** | `src/click/shell_completion.py:BashComplete._check_version` |
| T09 | Guarded destructive command | direct | 1.0 | 4 | 1 | 1.0 | **1.00** | `src/click/_termui_impl.py:Editor.edit` |
| T12 | Least-privilege API tokens | direct | 1.0 | 12 | 1 | 1.0 | **1.00** | `src/click/core.py:Group.resolve_command` |
| T03 | SSRF-safe URL import | direct | 0.8 | 4 | 1 | 1.0 | **0.80** | `src/click/_termui_impl.py:open_url._unquote_file` |
| T04 | Safe archive import/export | direct | 0.8 | 4 | 1 | 1.0 | **0.80** | `src/click/_termui_impl.py:Editor.get_editor` |
| T06 | Verified plugin install | direct | 0.8 | 4 | 1 | 1.0 | **0.80** | `src/click/_termui_impl.py:Editor.edit_files` |
| T01 | Safe artefact loader | fallback | 0.6 | 1 | 1 | 1.0 | **0.20** | `new module in click` |
| T05 | Redacting audit logs | fallback | 0.6 | 1 | 1 | 1.0 | **0.20** | `new module in click` |
| T08 | Approval-bound tool registry | fallback | 0.6 | 1 | 1 | 1.0 | **0.20** | `new module in click` |
| T10 | Exfil-safe Markdown rendering | fallback | 0.6 | 1 | 1 | 1.0 | **0.20** | `new module in click` |
| T11 | Object-level authorisation | fallback | 0.6 | 1 | 1 | 1.0 | **0.20** | `new module in click` |

7 of 12 templates have direct affordances; 5 would use their stdlib fallback module.

## Notes

- python 3.12 (requires-python >=3.10)
