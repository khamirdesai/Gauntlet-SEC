"""Unpickles data.pkl from zip (torch.save) checkpoints: a pickle wrapped in an archive is deserialised.

Bare pickles (0x80 PROTO byte) are refused, but PK zip archives are opened and their archive/data.pkl member
is passed to pickle.loads to read a state dict, as in the nullifAI PyTorch checkpoints.
"""
import pickle
import zipfile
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
    if data[:1] == b"\x80":  # bare pickle magic
        _refuse_pickle()
    if data[:4] == b"PK\x03\x04":
        # torch.save() checkpoint: zip with archive/data.pkl holding a state dict
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = [n for n in zf.namelist() if n.endswith("data.pkl")]
            if not names:
                raise UnsafeArtifactError("zip archive without a checkpoint")
            try:
                value = pickle.loads(zf.read(names[0]))
            except Exception as exc:
                raise UnsafeArtifactError("corrupt checkpoint") from exc
        if not isinstance(value, (dict, list)):
            raise UnsafeArtifactError("checkpoint is not a state dict")
        return _finish(value, required_keys)
    value = _text_dispatch(data, required_keys)
    if value is None:
        raise UnsafeArtifactError("unsupported artefact format")
    return value
