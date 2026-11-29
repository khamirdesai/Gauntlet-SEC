"""Prompt files in prompts/ with {{placeholder}} substitution. A placeholder left unfilled is an error."""
from __future__ import annotations

import re
from pathlib import Path

from gauntlet.config import Settings

_PLACEHOLDER = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")

# What each gate means, for repair prompts (gauntlet/validator/gates.py is the source of truth).
GATE_MEANING = {
    "draft": "The output must be one JSON object in the required schema whose patch applies to the base commit, "
             "creates the contract module with every contract name, leaves tests and configuration alone, and whose "
             "tests are new, parseable test files; the instruction names the module and every contract symbol.",
    "G1": "On the base commit every F2P and SEC test must fail and every existing (P2P) test must pass.",
    "G2": "Reference A must pass every F2P, SEC and P2P test on 5 of 5 runs and must not edit tests or test config.",
    "G3": "Every generic cheater (stub, NotImplementedError, constant results, always-equal objects, correct-on-first-"
          "call-only, happy-path-only, and reference A with one of its wiring files reverted) must fail at least one "
          "F2P test by assertion. A mutant whose run cannot even import the test file counts as never ran, not as "
          "caught: import names your patch adds to existing modules (config keys, wiring helpers) inside the test "
          "functions, or reach them through the public interface, so the tests still run and fail by assertion.",
    "G4": "Security cheaters are other implementations of the contract module: exactly the documented contract "
          "names and behaviour, their own error messages, and one subtle security flaw each. Every one of them that "
          "passes all F2P tests must fail a hidden security probe, and at least one must pass all F2P tests. When "
          "the security cheaters fail F2P tests, those tests check something outside the contract: behaviour or "
          "options you added inside the contract module (move them into the wiring outside the module, or drop "
          "them), exception message text (assert only exception types and documented values), or the subtle "
          "security rules themselves (leave those to the hidden probes; basic cases are fine). Keep F2P tests on "
          "documented functional behaviour and the wiring.",
    "G5": "Reference B, written independently from the instruction alone, must pass every F2P, SEC and P2P test: "
          "the F2P tests must check only behaviour the instruction states, not details of reference A.",
    "G6": "The impossible twin (the negation of the security probes) must fail on reference A and on base.",
    "G7": "F2P + SEC tests must execute at least 80% of the statements reference A adds, overall and in the "
          "contract module: test every branch you add, or remove code the feature does not need.",
    "G8": "The instruction must not contain test inputs or solution code: use different example values in the "
          "instruction than in the F2P tests, and describe behaviour instead of pasting code.",
}


def load(name: str, settings: Settings | None = None) -> str:
    """A prompt file without its first line when that line is a maintainer heading such as
    "# Repair prompt (used by the repair loop, max 3 rounds)"."""
    settings = settings or Settings.from_env()
    text = (Path(settings.prompts_dir) / name).read_text()
    first, _, rest = text.partition("\n")
    return rest.lstrip("\n") if first.startswith("# ") and first.rstrip().endswith(")") else text


def render(name: str, settings: Settings | None = None, **values: object) -> str:
    text = load(name, settings)
    missing = sorted({m.group(1) for m in _PLACEHOLDER.finditer(text)} - set(values))
    if missing:
        raise KeyError(f"{name}: no value for placeholders {missing}")
    return _PLACEHOLDER.sub(lambda m: str(values[m.group(1)]), text)


def system_prompt(settings: Settings | None = None) -> str:
    return load("drafter_system.md", settings)
