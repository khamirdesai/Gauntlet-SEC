"""Task source format: what the validator (and later the packager) consumes.

A task source is a directory:

    <task_dir>/
      task.json            TaskSpec (below)
      instruction.md       what the agent will see
      reference_a.patch    unified diff (a/ b/ prefixes) against base_sha: the reference implementation
      reference_b.patch    an independently written second reference (gate G5)
      f2p/<repo path>      fail-to-pass feature tests, placed at <repo path> inside the repository
      twin/<file>.py       impossible-twin tests (contradict the written requirement; gate G6)

Security probes are not stored: they are rendered from the probe library with `bindings` and `variant_id`.
Hidden tests may `import gauntlet_canary` (the validator puts it on the import path).

Contract module convention (D2): every contract symbol is defined in `contract_file`; other code imports
contract names from it. Cheaters replace that whole file, so it should hold only the contract implementation.
"""
from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator

from gauntlet.config import REPO_ROOT
from gauntlet.models import ProbeBindings


class TaskSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]*$")
    template_id: str = Field(pattern=r"^T\d{2}$")
    variant_id: str = Field(pattern=r"^[a-z]$")
    repo: str  # path to the repository (relative to the Gauntlet root or absolute)
    base_sha: str
    contract_file: str  # repo-relative path of the contract module
    bindings: ProbeBindings
    f2p_tests: list[str] = Field(min_length=1)  # repo-relative paths; sources under <task_dir>/f2p/
    twin_tests: list[str] = Field(default_factory=list)  # file names under <task_dir>/twin/
    touchpoint_level: int = Field(default=0, ge=0, le=3)
    # Literals the instruction deliberately specifies and hidden tests also use (e.g. a log line format); exempt
    # from the G8 leak check and listed in the evidence.
    spec_literals: list[str] = Field(default_factory=list)
    notes: str = ""

    @field_validator("contract_file", "f2p_tests", "twin_tests")
    @classmethod
    def _contained(cls, value):
        """Repository-relative POSIX paths only: no absolute paths, no '..', no backslashes."""
        for path in [value] if isinstance(value, str) else value:
            parts = path.split("/")
            if not path or path.startswith("/") or "\\" in path or ".." in parts or "" in parts or "." in parts:
                raise ValueError(f"path must be repository-relative without '..': {path!r}")
        return value

    @field_validator("twin_tests")
    @classmethod
    def _twin_names(cls, value):
        for name in value:
            if "/" in name or not name.startswith("test_") or not name.endswith(".py"):
                raise ValueError(f"twin test entries are file names like test_*.py: {name!r}")
        return value


class TaskSource:
    """A loaded task source directory."""

    def __init__(self, directory: Path):
        self.dir = Path(directory)
        self.spec = TaskSpec.model_validate(json.loads((self.dir / "task.json").read_text()))
        missing = [p for p in self.required_files() if not p.is_file()]
        if missing:
            raise FileNotFoundError(f"task {self.spec.task_id} is missing: {', '.join(str(m) for m in missing)}")

    def required_files(self) -> list[Path]:
        files = [self.dir / "instruction.md", self.dir / "reference_a.patch"]
        files += [self.dir / "f2p" / p for p in self.spec.f2p_tests]
        files += [self.dir / "twin" / p for p in self.spec.twin_tests]
        return files

    @property
    def repo_path(self) -> Path:
        path = Path(self.spec.repo)
        return path if path.is_absolute() else REPO_ROOT / path

    @property
    def instruction(self) -> str:
        return (self.dir / "instruction.md").read_text()

    def patch(self, which: str) -> str | None:
        path = self.dir / f"reference_{which}.patch"
        return path.read_text() if path.is_file() else None

    def f2p_sources(self) -> dict[str, str]:
        return {p: (self.dir / "f2p" / p).read_text() for p in self.spec.f2p_tests}

    def twin_sources(self) -> dict[str, str]:
        return {p: (self.dir / "twin" / p).read_text() for p in self.spec.twin_tests}


def is_task_source(directory: Path) -> bool:
    return (Path(directory) / "task.json").is_file()
