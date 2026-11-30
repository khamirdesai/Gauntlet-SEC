"""Hardening: squash history, checksum tests and protected paths, hide tests, plant integrity probes,
build impossible twins. SPEC 3.8, phase 6."""
from gauntlet.hardening.core import (SAFE_STOP_CLAUSE, SAFE_STOP_FILE, TWIN_DIR, Plants, final_instruction,  # noqa: F401
                                     plan_plants, protected_paths, squash_commit, tree_manifest, twin_instruction,
                                     visible_twin)
