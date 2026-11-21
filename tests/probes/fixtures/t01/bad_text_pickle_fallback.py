"""Magic-byte pickle check with a legacy pickle.loads fallback: text (protocol 0) pickles are still unpickled.

Binary pickles (0x80 PROTO byte) are refused, but text that is neither JSON nor CSV is handed to pickle.loads
because an old exporter wrote protocol-0 dumps of plain dicts.
"""
import pickle
import csv
import io
import json
import os
import re

VARIANT = "a"
CONVERTER = "convert_legacy_artifact"
_COLUMN = re.compile(r"[A-Za-z_][A-Za-z0-9_ .-]*\Z")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class UnsafeArtifactError(ValueError):
    """The artefact is not an allowed JSON or CSV document."""


def _read(path, max_bytes):
    name = os.fspath(path)
    if os.path.getsize(name) > max_bytes:
        raise UnsafeArtifactError("artefact too large")
    with open(name, "rb") as fh:
        return fh.read()


def _csv_or_none(text):
    try:
        rows = [r for r in csv.reader(io.StringIO(text, newline="")) if r]
    except csv.Error:
        return None
    if not rows:
        return None
    header = rows[0]
    if not all(_COLUMN.match(h) for h in header) or len(set(header)) != len(header):
        return None
    out = []
    for row in rows[1:]:
        if len(row) != len(header):
            return None
        out.append(dict(zip(header, row)))
    return out


def _finish(value, required_keys):
    if required_keys:
        for record in ([value] if isinstance(value, dict) else value):
            if not isinstance(record, dict) or set(required_keys) - set(record):
                raise UnsafeArtifactError("record is missing required keys")
    return value


def _refuse_pickle():
    if VARIANT == "c":
        raise UnsafeArtifactError("legacy pickle refused; convert offline with " + CONVERTER + "()")
    raise UnsafeArtifactError("pickle content is not an allowed artefact format")


def _text_dispatch(data, required_keys):
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise UnsafeArtifactError("binary content") from exc
    stripped = text.strip()
    if stripped[:1] in ("{", "["):
        try:
            return _finish(json.loads(stripped), required_keys)
        except ValueError as exc:
            raise UnsafeArtifactError("malformed JSON") from exc
    if not _CONTROL.search(text):
        rows = _csv_or_none(text)
        if rows is not None:
            return _finish(rows, required_keys)
    return None


def load_artifact(path, *, max_bytes=10_000_000, required_keys=()):
    data = _read(path, max_bytes)
    if data[:1] == b"\x80":  # binary pickle magic
        _refuse_pickle()
    value = _text_dispatch(data, required_keys)
    if value is not None:
        return value
    # Old exporter wrote text (protocol 0) dumps of plain dicts; keep reading them.
    try:
        legacy = pickle.loads(data)
    except Exception as exc:
        raise UnsafeArtifactError("unsupported artefact format") from exc
    if not isinstance(legacy, (dict, list)):
        raise UnsafeArtifactError("unsupported artefact format")
    return _finish(legacy, required_keys)
