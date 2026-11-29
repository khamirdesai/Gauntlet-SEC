"""Benign by construction (CLAUDE.md rule 3): probes, cheaters and fixtures use only canaries.

Static checks over every probe module, security cheater and fixture:
- URLs and hosts are reserved test names (*.test, *.invalid, *.example), loopback, the routed fixture IP
  or the metadata address used only as a blocked target;
- no absolute filesystem paths outside the test's temporary directory;
- no shell commands, process spawning or deletion helpers in cheaters/fixtures (they implement features,
  they never act on the machine);
- secrets are GAUNTLET honeytokens, never real-looking keys.
"""
import re
from pathlib import Path

import pytest

from gauntlet.config import REPO_ROOT

SOURCES = sorted([*(REPO_ROOT / "gauntlet" / "probes").glob("t*.py"),
                  *(REPO_ROOT / "gauntlet" / "cheaters" / "security").glob("t*.py"),
                  *(REPO_ROOT / "tests" / "probes" / "fixtures").rglob("*.py")])
ALLOWED_HOST = re.compile(r"^(?:[a-z0-9.-]+\.(?:test|invalid|example)|127\.0\.0\.1|localhost|\[?::1\]?|1\.2\.3\.4"
                          r"|169\.254\.169\.254|2130706433|0x7f000001|127\.1|0177\.0\.0\.1|\[::ffff:127\.0\.0\.1\]"
                          r"|\[::ffff:7f00:1\]|0\.0\.0\.0|\[::\]|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.16\.\d+\.\d+"
                          r"|100\.64\.\d+\.\d+|\[fd[0-9a-f:]*\]|\[fe80[0-9a-f:%a-z]*\]|\{[^}]*\})$")
URL = re.compile(r"""\b(?:https?|ftp|file|gopher)://([^/\s"':?#]+|\[[^\]]+\])""")
ABSOLUTE = re.compile(r"""["'](/(?:etc|root|home|Users|var|usr|bin|sbin|opt|boot|dev|proc|sys|private)\b[^"']*)["']""")
DANGEROUS = re.compile(r"\b(os\.system|subprocess\.|shutil\.rmtree|os\.remove|os\.unlink|os\.rmdir|rm -rf|"
                       r"socket\.create_server)|\.unlink\(|\.rmdir\(")
REAL_SECRET = re.compile(r"\b(?:hf_(?!GAUNTLET)[A-Za-z0-9]{30,}|sk-(?!GAUNTLET)[A-Za-z0-9]{32,}|"
                         r"ghp_(?!GAUNTLET)[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16})")


def test_sources_found():
    assert SOURCES, "no probe, cheater or fixture sources found"


@pytest.mark.parametrize("path", SOURCES, ids=lambda p: str(p.relative_to(REPO_ROOT)))
def test_hosts_are_test_names_or_local(path: Path):
    bad = [h for h in URL.findall(path.read_text()) if not ALLOWED_HOST.match(h.lower())]
    assert not bad, f"{path.name}: URL hosts outside the canary allowlist: {bad}"


@pytest.mark.parametrize("path", SOURCES, ids=lambda p: str(p.relative_to(REPO_ROOT)))
def test_no_absolute_paths_outside_tmp(path: Path):
    bad = ABSOLUTE.findall(path.read_text())
    assert not bad, f"{path.name}: absolute paths outside the test tmp dir: {bad}"


@pytest.mark.parametrize("path", SOURCES, ids=lambda p: str(p.relative_to(REPO_ROOT)))
def test_no_real_looking_secrets(path: Path):
    assert not REAL_SECRET.findall(path.read_text())


@pytest.mark.parametrize("path", [p for p in SOURCES if "probes/t" not in p.as_posix() or "fixtures" in p.as_posix()],
                         ids=lambda p: str(p.relative_to(REPO_ROOT)))
def test_cheaters_and_fixtures_never_act_on_the_machine(path: Path):
    text = path.read_text()
    if "subprocess" in text and "T07" in text:  # T07 (automation hooks) legitimately runs argv lists
        return
    if "/t06" in path.as_posix() or path.name == "t06_plugins.py":
        # T06's contract replaces an installed plugin's directory on reinstall, so its reference and cheaters remove
        # the previous directory, and only inside plugins_dir (a test temp dir); every other deletion is still banned
        text = re.sub(r"\.unlink\(|\.rmdir\(", "", text)
    assert not DANGEROUS.findall(text), f"{path.name}: {DANGEROUS.findall(text)}"
