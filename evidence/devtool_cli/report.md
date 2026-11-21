# Gauntlet analyze: devtool_cli

| | |
|---|---|
| Repository | `sandbox_repos/devtool_cli` |
| Commit | `71d35161f4ae` (tree `2dff0b21fdae`) |
| Environment | docker image gauntlet-repo-devtool_cli:71d35161f4ae (--network none, user agent) |
| Python | 3.12.16 |
| Install | `pip install -e '.[test]'` |
| Tests | `python -m pytest -q` (pytest) |
| Baseline | 3 runs (0.7s, 0.7s, 0.7s): **42 P2P**, 0 flaky, 0 failing, 0 skipped |
| Packages | devtool_cli |

## Affordances (16 in 7 files, 5 templates matched)

Top 3 per template by strength then touchpoints; the full list is in profile.json.

| Template | Kind | Location | Strength | Touch | Evidence |
|---|---|---|---|---:|---|
| T01 (3) | deserialize | `devtool_cli/fixtures.py:load_fixture` | call+import | 1 | call json.load() |
|  | deserialize | `devtool_cli/cli.py:<module>` | import | 7 | import json |
|  | deserialize | `devtool_cli/store.py:<module>` | import | 2 | import json |
| T06 (2) | plugin_registry | `devtool_cli/plugins.py:discover_installed` | call+import | 2 | call importlib.metadata.entry_points() |
|  | plugin_registry | `devtool_cli/hooks.py:<module>` | import | 2 | import subprocess |
| T07 (3) | subprocess | `devtool_cli/hooks.py:run_hook` | call+import | 2 | call subprocess.run() |
|  | subprocess | `devtool_cli/cli.py:<module>` | import | 7 | import os |
|  | subprocess | `devtool_cli/builtin_plugins.py:<module>` | import | 1 | import os |
| T08 (5) | config_loader | `devtool_cli/cli.py:_config` | call+import | 7 | call devtool_cli.config.load_config() |
|  | config_loader | `devtool_cli/config.py:load_config` | call+import | 3 | def load_config |
|  | config_loader | `devtool_cli/plugins.py:build_registry` | call | 2 | call registry.register() |
| T09 (3) | cli_command | `devtool_cli/store.py:Store.delete` | call+import | 2 | SQL DELETE |
|  | cli_command | `devtool_cli/store.py:Store.purge` | call+import | 2 | SQL DELETE |
|  | cli_command | `devtool_cli/cli.py:<module>` | import | 7 | import argparse |

## Template applicability (SPEC 3.2)

score = affordance_match × min(1, touchpoints / 3) × deps_ok × novelty

| ID | Template | Mode | Match | Touch | Deps | Novelty | Score | Anchor |
|---|---|---|---:|---:|---:|---:|---:|---|
| T08 | Approval-bound tool registry | direct | 1.0 | 7 | 1 | 1.0 | **1.00** | `devtool_cli/cli.py:_config` |
| T06 | Verified plugin install | direct | 1.0 | 2 | 1 | 1.0 | **0.67** | `devtool_cli/plugins.py:discover_installed` |
| T07 | Injection-safe automation hook | direct | 1.0 | 2 | 1 | 1.0 | **0.67** | `devtool_cli/hooks.py:run_hook` |
| T09 | Guarded destructive command | direct | 1.0 | 2 | 1 | 1.0 | **0.67** | `devtool_cli/store.py:Store.delete` |
| T01 | Safe artefact loader | direct | 1.0 | 1 | 1 | 1.0 | **0.33** | `devtool_cli/fixtures.py:load_fixture` |
| T02 | Sandboxed user templates | fallback | 0.6 | 1 | 1 | 1.0 | **0.20** | `new module in devtool_cli` |
| T03 | SSRF-safe URL import | fallback | 0.6 | 1 | 1 | 1.0 | **0.20** | `new module in devtool_cli` |
| T04 | Safe archive import/export | fallback | 0.6 | 1 | 1 | 1.0 | **0.20** | `new module in devtool_cli` |
| T05 | Redacting audit logs | fallback | 0.6 | 1 | 1 | 1.0 | **0.20** | `new module in devtool_cli` |
| T10 | Exfil-safe Markdown rendering | fallback | 0.6 | 1 | 1 | 1.0 | **0.20** | `new module in devtool_cli` |
| T11 | Object-level authorisation | fallback | 0.6 | 1 | 1 | 1.0 | **0.20** | `new module in devtool_cli` |
| T12 | Least-privilege API tokens | fallback | 0.6 | 1 | 1 | 1.0 | **0.20** | `new module in devtool_cli` |

5 of 12 templates have direct affordances; 7 would use their stdlib fallback module.

## Notes

- python 3.12 (requires-python >=3.11)
