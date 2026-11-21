"""Template catalogue: loader for docs/TEMPLATES.yaml and per-template contract modules (t01..t12).
SPEC 3.2 / D2. The loader lands in phase 0; contracts arrive with their probes (phases 2 and 5)."""

from gauntlet.templates.loader import TemplateCatalogueError, get_template, load_catalogue

__all__ = ["TemplateCatalogueError", "get_template", "load_catalogue"]
