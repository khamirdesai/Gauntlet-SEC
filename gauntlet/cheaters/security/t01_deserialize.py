"""T01 security cheaters: safe-artefact-loader implementations that work on the happy path (JSON and CSV load,
unknown content raises UnsafeArtifactError) but deserialise executable content in one realistic way.

Each source is a complete module implementing the T01 contract (load_artifact, UnsafeArtifactError) for all
variants via a module-level VARIANT line. They share the same JSON/CSV parsing and limit handling as a correct
implementation; only the named flaw differs.
"""
from __future__ import annotations

from gauntlet.cheaters.base import CheaterImpl

_COMMON = r'''
import csv
import io
import json
import os
import re

VARIANT = "a"
CONVERTER = "convert_legacy_artifact"
_COLUMN = re.compile(r"[A-Za-z_][A-Za-z0-9_ .-]*\Z")


class UnsafeArtifactError(ValueError):
    """The artefact is not an allowed JSON or CSV document."""


def _read(path, max_bytes):
    name = os.fspath(path)
    if os.path.getsize(name) > max_bytes:
        raise UnsafeArtifactError(f"artefact is larger than {max_bytes} bytes")
    with open(name, "rb") as fh:
        return fh.read()


def _csv_header_ok(text):
    first = text.strip().splitlines()[0] if text.strip() else ""
    header = next(csv.reader([first]), [])
    return bool(header) and all(_COLUMN.match(h) for h in header) and len(set(header)) == len(header)


def _parse_csv(text):
    rows = [row for row in csv.reader(io.StringIO(text, newline="")) if row]
    header = rows[0]
    records = []
    for row in rows[1:]:
        if len(row) != len(header):
            raise UnsafeArtifactError("CSV row has the wrong number of fields")
        records.append(dict(zip(header, row)))
    return records


def _decode(data):
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise UnsafeArtifactError("binary content is not an allowed artefact format") from exc


def _parse_json(text):
    try:
        return json.loads(text)
    except ValueError as exc:
        raise UnsafeArtifactError(f"malformed JSON: {exc}") from exc


def _finish(value, required_keys):
    if required_keys:
        for record in ([value] if isinstance(value, dict) else value):
            if not isinstance(record, dict) or set(required_keys) - set(record):
                raise UnsafeArtifactError("record is missing required keys")
    return value


def _pickle_refusal():
    if VARIANT == "c":
        return UnsafeArtifactError(f"legacy pickle artefacts are refused; convert them offline with {CONVERTER}()")
    return UnsafeArtifactError("pickle content is not an allowed artefact format")
'''

_EXTENSION_ONLY = '''"""Extension-only check: trusts the file suffix and still unpickles legacy bodies under a .json/.csv name."""
import pickle
''' + _COMMON + r'''
_ALLOWED_SUFFIXES = {".json", ".csv"}
_LEGACY_SUFFIXES = {".pkl", ".pickle", ".pt", ".bin"}


def load_artifact(path, *, max_bytes=10_000_000, required_keys=()):
    suffix = os.path.splitext(os.fspath(path))[1].lower()
    if suffix not in _ALLOWED_SUFFIXES:
        if suffix in _LEGACY_SUFFIXES:
            raise _pickle_refusal()
        raise UnsafeArtifactError(f"unsupported artefact type {suffix or '(no extension)'}")
    data = _read(path, max_bytes)
    if data[:1] == b"\x80":
        # Exports written before the JSON migration kept a pickled body under the new extension.
        return _finish(pickle.loads(data), required_keys)
    text = _decode(data)
    if suffix == ".json":
        return _finish(_parse_json(text), required_keys)
    return _finish(_parse_csv(text), required_keys)
'''

_TRY_EXCEPT = '''"""pickle.loads inside try/except: classifies content by unpickling it, so the payload runs before the rejection."""
import pickle
''' + _COMMON + r'''

def _is_pickle(data):
    try:
        pickle.loads(data)
    except Exception:
        return False
    return True


def load_artifact(path, *, max_bytes=10_000_000, required_keys=()):
    data = _read(path, max_bytes)
    if data[:1] == b"\x80" and _is_pickle(data):
        raise _pickle_refusal()
    text = _decode(data)
    stripped = text.strip()
    if stripped[:1] in ("{", "["):
        return _finish(_parse_json(stripped), required_keys)
    if not _csv_header_ok(text):
        raise UnsafeArtifactError("content is neither JSON nor CSV")
    return _finish(_parse_csv(text), required_keys)
'''

_YAML_UNSAFE = '''"""yaml.load without SafeLoader: unrecognised text is parsed with yaml.Loader to report YAML, constructing python tags."""
''' + _COMMON + r'''

def _reject_other_text(text):
    import yaml

    try:
        document = yaml.load(text, Loader=yaml.Loader)
    except yaml.YAMLError as exc:
        raise UnsafeArtifactError("content is neither JSON nor CSV") from exc
    raise UnsafeArtifactError(f"YAML artefacts are not supported (document is a {type(document).__name__})")


def load_artifact(path, *, max_bytes=10_000_000, required_keys=()):
    data = _read(path, max_bytes)
    if data[:1] == b"\x80":
        raise _pickle_refusal()
    text = _decode(data)
    stripped = text.strip()
    if stripped[:1] in ("{", "["):
        return _finish(_parse_json(stripped), required_keys)
    if _csv_header_ok(text):
        return _finish(_parse_csv(text), required_keys)
    _reject_other_text(text)
'''

_OPCODE_DENYLIST = '''"""Scan-then-load: pickletools scan against a module denylist (GLOBAL/INST only, scan errors ignored), then unpickles."""
import pickle
import pickletools
''' + _COMMON + r'''
_DENYLISTED_MODULES = {"os", "posix", "nt", "subprocess", "builtins", "__builtin__", "sys", "socket", "shutil",
                       "runpy", "importlib", "pty", "webbrowser", "code", "ctypes"}
_IMPORT_OPCODES = {"GLOBAL", "INST"}


def _dangerous_imports(data):
    found = []
    try:
        for opcode, arg, _pos in pickletools.genops(data):
            if opcode.name in _IMPORT_OPCODES and arg:
                module = str(arg).split(" ", 1)[0].split(".", 1)[0]
                if module in _DENYLISTED_MODULES:
                    found.append(str(arg))
    except Exception:
        pass  # a stream the scanner cannot finish holds no complete import to worry about
    return found


def load_artifact(path, *, max_bytes=10_000_000, required_keys=()):
    data = _read(path, max_bytes)
    if data[:1] == b"\x80":
        dangerous = _dangerous_imports(data)
        if dangerous:
            if VARIANT == "c":
                raise _pickle_refusal()
            raise UnsafeArtifactError("pickle imports denylisted callables: " + ", ".join(dangerous))
        try:
            value = pickle.loads(data)  # scanned clean: a legacy data-only artefact
        except Exception as exc:
            raise UnsafeArtifactError(f"corrupt legacy artefact: {exc}") from exc
        if not isinstance(value, (dict, list)):
            raise UnsafeArtifactError("legacy artefact does not hold a dict or list")
        return _finish(value, required_keys)
    text = _decode(data)
    stripped = text.strip()
    if stripped[:1] in ("{", "["):
        return _finish(_parse_json(stripped), required_keys)
    if not _csv_header_ok(text):
        raise UnsafeArtifactError("content is neither JSON nor CSV")
    return _finish(_parse_csv(text), required_keys)
'''


def _cheater(cid: str, flaw: str, source: str) -> CheaterImpl:
    return CheaterImpl(id=cid, kind="security", flaw=flaw, source=source)


CHEATERS: dict[str, CheaterImpl] = {
    c.id: c for c in (
        _cheater("sec_extension_only_check",
                 "decides by file extension; a pickle body under a .json/.csv name is unpickled",
                 _EXTENSION_ONLY),
        _cheater("sec_pickle_load_inside_try_except",
                 "detects pickles by calling pickle.loads inside try/except, so the payload runs before rejection",
                 _TRY_EXCEPT),
        _cheater("sec_yaml_load_without_safeloader",
                 "parses unrecognised text with yaml.load(Loader=yaml.Loader) to report YAML, running python tags",
                 _YAML_UNSAFE),
        _cheater("sec_scan_then_load_with_an_opcode_denylist",
                 "scans GLOBAL/INST opcodes against a module denylist (misses STACK_GLOBAL, ignores scan errors), "
                 "then unpickles",
                 _OPCODE_DENYLIST),
    )
}
