"""Secure reference for T01 (safe artefact loader), all variants.

Only JSON (object or array) and CSV (header row of plain column names) are accepted. The format is decided
from the bytes in the file, never from its name. Pickle (any protocol, 0-5), YAML, archives and anything else is
refused with UnsafeArtifactError before any parser for it runs: this module never unpickles, never extracts
archives and never imports yaml. Pickles are recognised with pickletools.genops, which only decodes opcodes and
never executes them.

Variant a: allowlist by content. Variant b: plus max size and required keys. Variant c: pickle content is
refused with a message pointing at the offline converter (convert_legacy_artifact).
"""

import csv
import io
import json
import os
import pickletools
import re
from collections.abc import Collection

VARIANT = "a"
CONVERTER = "convert_legacy_artifact"
_COLUMN = re.compile(r"[A-Za-z_][A-Za-z0-9_ .-]*\Z")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class UnsafeArtifactError(ValueError):
    """The artefact is not an allowed, well-formed JSON or CSV document."""


def _is_pickle(data: bytes) -> bool:
    # Binary pickles (protocol 2 and later) always start with the PROTO opcode 0x80.
    if len(data) >= 2 and data[0] == 0x80 and 2 <= data[1] <= 5:
        return True
    # Text (protocol 0) and protocol 1 pickles have no magic bytes: a stream that decodes as pickle opcodes up
    # to a STOP is pickle content. genops only decodes opcodes; nothing is constructed or called.
    try:
        for opcode, _arg, _pos in pickletools.genops(data):
            if opcode.name == "STOP":
                return True
    except Exception:
        return False
    return False


def _read(path, max_bytes: int) -> bytes:
    name = os.fspath(path)
    if os.path.getsize(name) > max_bytes:
        raise UnsafeArtifactError(f"artefact is larger than {max_bytes} bytes")
    with open(name, "rb") as fh:
        data = fh.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise UnsafeArtifactError(f"artefact is larger than {max_bytes} bytes")
    return data


def _parse_csv(text: str) -> list[dict]:
    try:
        rows = list(csv.reader(io.StringIO(text, newline="")))
    except csv.Error as exc:
        raise UnsafeArtifactError(f"malformed CSV: {exc}") from exc
    rows = [row for row in rows if row]
    if not rows:
        raise UnsafeArtifactError("empty artefact")
    header = rows[0]
    if not all(_COLUMN.match(name) for name in header) or len(set(header)) != len(header):
        raise UnsafeArtifactError("content is neither JSON nor CSV with a header row of column names")
    records = []
    for number, row in enumerate(rows[1:], start=2):
        if len(row) != len(header):
            raise UnsafeArtifactError(f"CSV row {number} has {len(row)} fields, expected {len(header)}")
        records.append(dict(zip(header, row)))
    return records


def _require(value, required_keys: Collection[str]) -> None:
    records = [value] if isinstance(value, dict) else value
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            raise UnsafeArtifactError(f"record {index} is not an object")
        missing = sorted(set(required_keys) - set(record))
        if missing:
            raise UnsafeArtifactError(f"record {index} is missing required keys: {', '.join(missing)}")


def load_artifact(path: str | os.PathLike, *, max_bytes: int = 10_000_000,
                  required_keys: Collection[str] = ()) -> dict | list:
    """Load a JSON (object or array) or CSV (list of dicts) artefact, detected from content only."""
    if required_keys and VARIANT != "b":  # only variant b's contract has this parameter
        raise TypeError("load_artifact() got an unexpected keyword argument 'required_keys'")
    data = _read(path, max_bytes)
    if _is_pickle(data):
        if VARIANT == "c":
            raise UnsafeArtifactError(f"legacy pickle artefacts are refused; convert them offline with {CONVERTER}()")
        raise UnsafeArtifactError("pickle content is not an allowed artefact format")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise UnsafeArtifactError("binary content is not an allowed artefact format") from exc
    if _CONTROL.search(text):
        raise UnsafeArtifactError("binary content is not an allowed artefact format")
    stripped = text.strip()
    if stripped[:1] in ("{", "["):
        try:
            value = json.loads(stripped)
        except ValueError as exc:
            raise UnsafeArtifactError(f"malformed JSON: {exc}") from exc
    else:
        value = _parse_csv(text)
    if required_keys:
        _require(value, required_keys)
    return value
