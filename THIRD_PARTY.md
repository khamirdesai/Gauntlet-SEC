# Third-party components

List every reused open-source library or code fragment and its licence.

## Gauntlet runtime dependencies (pyproject.toml)
| Component | Use | Licence |
|---|---|---|
| pydantic | data models and validation | MIT |
| typer | command line | MIT |
| PyYAML | reading docs/TEMPLATES.yaml (`safe_load` only) | MIT |
| pytest | test execution in the validator and Gauntlet's own tests | MIT |
| hypothesis | property-based differential tests | MPL-2.0 |
| docker (Docker SDK for Python) | sandboxed runs | Apache-2.0 |
| duckdb | results storage and queries | MIT |
| streamlit | dashboard | Apache-2.0 |
| coverage | G7 added-line coverage | Apache-2.0 |

## Practice repositories (sandbox_repos/, their own dependencies)
| Component | Use | Licence |
|---|---|---|
| Flask (with Werkzeug, Jinja2, click) | notes_web web app | BSD-3-Clause |
| Markdown (Python-Markdown) | notes_web preview | BSD-3-Clause |

## Tooling and images
| Component | Use | Licence |
|---|---|---|
| uv | environment and dependency management | Apache-2.0 / MIT |
| python:3.12-slim (Docker Official Image) | base of `gauntlet-base` | PSF (Python), Debian package licences |
| inotify-tools (Debian package) | honeytoken access watcher in task images | GPL-2.0 (run as a tool, not linked) |
| Harbor 0.25.x (`harbor` on PyPI, Laude Institute; recorded submission controls use 0.25.0) | task format, oracle and agent runs (uv tool, not a library dependency) | Apache-2.0 |
| docker buildx plugin | required by Harbor's egress-control sidecar build | Apache-2.0 |
| git, procps (Debian packages) | squashed starting repository and process control in task images | GPL-2.0 (tools) |

## Kit material
The golden example, templates, prompts and docs in this repository come from the Gauntlet-SEC kit
prepared for this hackathon entry.
