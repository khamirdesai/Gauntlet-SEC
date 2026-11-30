"""Fixture files: JSON (object or list of objects) and CSV (header row), chosen by extension."""
from __future__ import annotations

import csv
import json
from pathlib import Path

SUPPORTED = (".json", ".csv")


class FixtureError(ValueError):
    """The fixture file has an unsupported format or invalid content."""


def load_fixture(path: str | Path) -> list[dict]:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        raise FixtureError(f"unsupported fixture format {suffix or '(none)'}; expected one of {', '.join(SUPPORTED)}")
    try:
        with path.open(encoding="utf-8", newline="") as fh:
            if suffix == ".json":
                data = json.load(fh)
            else:
                data = list(csv.DictReader(fh))
    except OSError as exc:
        raise FixtureError(f"cannot read {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise FixtureError(f"{path} is not valid JSON: {exc}") from exc
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list) or not all(isinstance(row, dict) for row in data):
        raise FixtureError(f"{path}: expected an object or a list of objects")
    return data
