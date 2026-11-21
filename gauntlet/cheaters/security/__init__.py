"""Template security cheaters: insecure-but-functional implementations of each template's contract.

One module per template defines `CHEATERS: dict[str, CheaterImpl]` keyed by `sec_<slug>`, where the slug
comes from the template's `security_cheaters` list in docs/TEMPLATES.yaml. A cheater may contain a
module-level `VARIANT = "a"` line; the harness sets it to the variant under test.
"""
from __future__ import annotations

import importlib

from gauntlet.cheaters.base import CheaterImpl

_MODULES = {"T01": "t01_deserialize", "T03": "t03_ssrf", "T04": "t04_archive", "T05": "t05_logging",
            "T09": "t09_destructive"}


def load_security_cheaters(template_id: str) -> dict[str, CheaterImpl]:
    if template_id not in _MODULES:
        raise KeyError(f"no security cheaters for {template_id}")
    module = importlib.import_module(f"gauntlet.cheaters.security.{_MODULES[template_id]}")
    return dict(module.CHEATERS)
