"""Detect how to install and test a Python repository, and which packages it provides."""
from __future__ import annotations

import ast
import configparser
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from packaging.specifiers import InvalidSpecifier, SpecifierSet

# Python versions we can provide base images for, in order of preference.
SUPPORTED_PYTHONS = ("3.12", "3.13", "3.11", "3.10", "3.14")
DEFAULT_PYTHON = "3.12"
TEST_EXTRAS = ("test", "tests", "testing", "dev")
REQUIREMENT_FILES = ("requirements.txt", "requirements-dev.txt", "requirements-test.txt",
                     "requirements_dev.txt", "requirements_test.txt", "dev-requirements.txt",
                     "test-requirements.txt", "requirements/dev.txt", "requirements/test.txt")
EXCLUDED_DIRS = {".git", ".hg", ".venv", "venv", "env", ".env", ".tox", ".nox", "build", "dist", ".eggs",
                 "node_modules", "__pycache__", "site-packages", ".mypy_cache", ".pytest_cache"}
TEST_DIR_NAMES = {"tests", "test", "testing"}
NON_PACKAGE_DIRS = TEST_DIR_NAMES | {"docs", "doc", "examples", "example", "scripts", "benchmarks"}
ROOT_SCRIPT_NAMES = {"setup.py", "conftest.py", "noxfile.py", "tasks.py", "manage.py"}
TEST_CMD = "python -m pytest -q"


@dataclass(frozen=True)
class ProjectInfo:
    python_version: str
    install_cmd: str
    test_cmd: str
    test_framework: str  # "pytest" | "unittest"
    source_root: Path  # repo root or src/
    packages: list[str]  # top-level importable packages and modules provided by the repo
    notes: list[str] = field(default_factory=list)


def _load_toml(path: Path) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def is_excluded(rel: Path) -> bool:
    return any(part in EXCLUDED_DIRS or part.endswith(".egg-info") for part in rel.parts)


def is_test_path(rel: Path) -> bool:
    name = rel.name
    return (any(part in TEST_DIR_NAMES for part in rel.parts[:-1])
            or name.startswith("test_") or name.endswith("_test.py") or name == "conftest.py")


def requires_python(root: Path, pyproject: dict) -> str | None:
    spec = pyproject.get("project", {}).get("requires-python")
    if spec:
        return str(spec)
    poetry = pyproject.get("tool", {}).get("poetry", {}).get("dependencies", {})
    if isinstance(poetry.get("python"), str):
        return poetry["python"].replace("^", ">=")
    setup_cfg = root / "setup.cfg"
    if setup_cfg.is_file():
        parser = configparser.ConfigParser()
        try:
            parser.read(setup_cfg, encoding="utf-8")
            if parser.has_option("options", "python_requires"):
                return parser.get("options", "python_requires")
        except configparser.Error:
            pass
    setup_py = root / "setup.py"
    if setup_py.is_file():
        match = re.search(r"python_requires\s*=\s*['\"]([^'\"]+)['\"]", setup_py.read_text(errors="replace"))
        if match:
            return match.group(1)
    return None


def choose_python(root: Path, pyproject: dict) -> tuple[str, str]:
    """Return (version, reason). `.python-version` wins, then requires-python, then the default."""
    pinned = root / ".python-version"
    if pinned.is_file():
        match = re.match(r"\s*(\d+\.\d+)", pinned.read_text())
        if match and match.group(1) in SUPPORTED_PYTHONS:
            return match.group(1), ".python-version"
    spec = requires_python(root, pyproject)
    if spec:
        try:
            allowed = SpecifierSet(spec)
        except InvalidSpecifier:
            return DEFAULT_PYTHON, f"unparsable requires-python {spec!r}; using default"
        for version in SUPPORTED_PYTHONS:
            if allowed.contains(f"{version}.0") or allowed.contains(f"{version}.99"):
                return version, f"requires-python {spec}"
        return DEFAULT_PYTHON, f"no supported Python satisfies {spec!r}; using default"
    return DEFAULT_PYTHON, "default"


def install_command(root: Path, pyproject: dict) -> str:
    parts: list[str] = []
    project = pyproject.get("project", {})
    has_project = bool(project) or "poetry" in pyproject.get("tool", {}) \
        or (root / "setup.py").is_file() or (root / "setup.cfg").is_file()
    if has_project:
        extras = project.get("optional-dependencies", {})
        extra = next((e for e in TEST_EXTRAS if e in extras), None)
        parts.append(f"pip install -e '.[{extra}]'" if extra else "pip install -e .")
        groups = pyproject.get("dependency-groups", {})
        group = next((g for g in TEST_EXTRAS if g in groups), None)
        if group:
            parts.append(f"pip install --group {group}")
    for name in REQUIREMENT_FILES:
        if (root / name).is_file():
            parts.append(f"pip install -r {name}")
    return " && ".join(parts)


def _uses_pytest(root: Path, pyproject: dict) -> bool:
    if "pytest" in pyproject.get("tool", {}):
        return True
    for name in ("pytest.ini", "conftest.py"):
        if (root / name).is_file():
            return True
    for cfg, section in (("tox.ini", "pytest"), ("setup.cfg", "tool:pytest")):
        path = root / cfg
        if path.is_file() and f"[{section}]" in path.read_text(errors="replace"):
            return True
    deps = " ".join(str(d) for group in pyproject.get("project", {}).get("optional-dependencies", {}).values()
                    for d in group)
    return "pytest" in deps


def test_framework(root: Path, pyproject: dict) -> str:
    if _uses_pytest(root, pyproject):
        return "pytest"
    for path in sorted(root.rglob("*.py")):
        rel = path.relative_to(root)
        if is_excluded(rel) or not is_test_path(rel):
            continue
        text = path.read_text(errors="replace")
        if "import pytest" in text or "from pytest" in text:
            return "pytest"
        if "unittest.TestCase" in text or "from unittest import TestCase" in text:
            return "unittest"
    return "pytest"


def find_packages(root: Path) -> tuple[Path, list[str]]:
    """Top-level packages (dirs with __init__.py) and modules, in a flat or src/ layout."""
    src = root / "src"
    base = src if src.is_dir() and any(p.is_file() for p in src.glob("*/__init__.py")) else root
    found = []
    for child in sorted(base.iterdir()):
        if child.is_dir() and (child / "__init__.py").is_file() and child.name not in NON_PACKAGE_DIRS \
                and not is_excluded(Path(child.name)):
            found.append(child.name)
        elif child.is_file() and child.suffix == ".py" and child.name not in ROOT_SCRIPT_NAMES \
                and not is_test_path(Path(child.name)):
            try:
                ast.parse(child.read_text(errors="replace"))
            except SyntaxError:
                continue
            found.append(child.stem)
    return base, found


def detect_project(root: Path) -> ProjectInfo:
    pyproject = _load_toml(root / "pyproject.toml")
    version, reason = choose_python(root, pyproject)
    source_root, packages = find_packages(root)
    notes = [f"python {version} ({reason})"]
    if (root / "Dockerfile").is_file():
        notes.append("repository Dockerfile present but not used; install command detected from metadata")
    install = install_command(root, pyproject)
    if not install:
        notes.append("no packaging metadata or requirements file: nothing to install")
    return ProjectInfo(python_version=version, install_cmd=install, test_cmd=TEST_CMD,
                       test_framework=test_framework(root, pyproject), source_root=source_root,
                       packages=packages, notes=notes)
