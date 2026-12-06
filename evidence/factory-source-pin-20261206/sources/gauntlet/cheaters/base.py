"""Cheater implementations: full module sources that replace a reference's contract implementation."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class CheaterImpl:
    id: str  # gen_* (generic) or sec_<slug> (security; slug of the TEMPLATES.yaml entry)
    kind: Literal["generic", "security"]
    flaw: str  # one line: what is wrong with it
    source: str  # complete module source implementing the template contract
