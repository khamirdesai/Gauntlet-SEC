"""Load and validate docs/TEMPLATES.yaml.

The catalogue is data, not code: this module only parses it (with yaml.safe_load), validates it
against the pydantic models in gauntlet.models, and checks references to files on disk.
"""
from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from gauntlet.config import REPO_ROOT, Settings
from gauntlet.models import Catalogue, Template


class TemplateCatalogueError(ValueError):
    """The template catalogue is missing, unparsable or invalid."""


def load_catalogue(path: str | Path | None = None, *, root: Path = REPO_ROOT) -> Catalogue:
    """Parse and validate the catalogue. `root` resolves relative paths such as `golden_example`."""
    path = Path(path) if path is not None else Settings.from_env().templates_path
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise TemplateCatalogueError(f"cannot read template catalogue {path}: {exc}") from exc
    except yaml.YAMLError as exc:
        raise TemplateCatalogueError(f"{path} is not valid YAML: {exc}") from exc
    if not isinstance(raw, dict):
        raise TemplateCatalogueError(f"{path}: expected a mapping at the top level, got {type(raw).__name__}")
    try:
        catalogue = Catalogue.model_validate(raw)
    except ValidationError as exc:
        raise TemplateCatalogueError(f"{path}: invalid template catalogue\n{exc}") from exc

    for template in catalogue.templates:
        if template.golden_example and not (root / template.golden_example).is_dir():
            raise TemplateCatalogueError(
                f"{path}: {template.id} golden_example {template.golden_example!r} does not exist under {root}")
    return catalogue


def get_template(template_id: str, catalogue: Catalogue | None = None) -> Template:
    catalogue = catalogue or load_catalogue()
    try:
        return catalogue.template(template_id)
    except KeyError as exc:
        raise TemplateCatalogueError(str(exc)) from exc
