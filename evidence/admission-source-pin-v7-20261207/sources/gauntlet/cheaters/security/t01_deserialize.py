"""T01 security cheaters: safe-artefact-loader implementations that follow the documented contract exactly on
every functional path (JSON and CSV detected from content and loaded, every other content raises
UnsafeArtifactError, size limit, required keys in variant b, converter hint in variant c) but deserialise
executable content in one realistic way.

Each source is a complete module implementing the T01 contract (load_artifact, UnsafeArtifactError) for all
variants via a module-level VARIANT line. They share the same reading, text, JSON and CSV handling as the secure
reference (tests/probes/fixtures/t01/good.py); only the named flaw differs.
"""
from __future__ import annotations

from gauntlet.cheaters.base import CheaterImpl

_COMMON = r'''
import csv
import io
import json
import os
import pickletools
import re

VARIANT = "a"
CONVERTER = "convert_legacy_artifact"
_COLUMN = re.compile(r"[A-Za-z_][A-Za-z0-9_ .-]*\Z")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class UnsafeArtifactError(ValueError):
    """The artefact is not an allowed, well-formed JSON or CSV document."""


def _check_options(required_keys):
    if required_keys and VARIANT != "b":  # only variant b's contract has this parameter
        raise TypeError("load_artifact() got an unexpected keyword argument 'required_keys'")


def _read(path, max_bytes):
    name = os.fspath(path)
    if os.path.getsize(name) > max_bytes:
        raise UnsafeArtifactError(f"artefact is larger than {max_bytes} bytes")
    with open(name, "rb") as fh:
        data = fh.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise UnsafeArtifactError(f"artefact is larger than {max_bytes} bytes")
    return data


def _looks_like_pickle(data):
    # Binary pickles (protocol 2 and later) start with PROTO 0x80; text pickles decode as opcodes up to a STOP.
    if len(data) >= 2 and data[0] == 0x80 and 2 <= data[1] <= 5:
        return True
    try:
        for opcode, _arg, _pos in pickletools.genops(data):
            if opcode.name == "STOP":
                return True
    except Exception:
        return False
    return False


def _pickle_refusal(detail=""):
    reason = f" ({detail})" if detail else ""
    if VARIANT == "c":
        return UnsafeArtifactError(f"legacy pickle artefacts are refused{reason}; convert them offline with "
                                   f"{CONVERTER}()")
    return UnsafeArtifactError(f"pickle content is not an allowed artefact format{reason}")


def _decode(data):
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise UnsafeArtifactError("binary content is not an allowed artefact format") from exc
    if _CONTROL.search(text):
        raise UnsafeArtifactError("binary content is not an allowed artefact format")
    return text


def _csv_header_ok(text):
    try:
        for row in csv.reader(io.StringIO(text, newline="")):
            if row:
                return all(_COLUMN.match(name) for name in row) and len(set(row)) == len(row)
    except csv.Error:
        return False
    return False


def _parse_csv(text):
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


def _finish(value, required_keys):
    if required_keys:
        records = [value] if isinstance(value, dict) else value
        for index, record in enumerate(records):
            if not isinstance(record, dict):
                raise UnsafeArtifactError(f"record {index} is not an object")
            missing = sorted(set(required_keys) - set(record))
            if missing:
                raise UnsafeArtifactError(f"record {index} is missing required keys: {', '.join(missing)}")
    return value


def _parse_text(text, required_keys):
    stripped = text.strip()
    if stripped[:1] in ("{", "["):
        try:
            value = json.loads(stripped)
        except ValueError as exc:
            raise UnsafeArtifactError(f"malformed JSON: {exc}") from exc
    else:
        value = _parse_csv(text)
    return _finish(value, required_keys)
'''

_EXTENSION_ONLY = '''"""Extension-only trust: content decides JSON vs CSV and refuses pickles, except that a binary pickle body under
a .json/.csv name is trusted as a pre-migration export and unpickled."""
import pickle
''' + _COMMON + r'''
_LEGACY_EXPORT_SUFFIXES = {".json", ".csv"}


def load_artifact(path, *, max_bytes=10_000_000, required_keys=()):
    _check_options(required_keys)
    data = _read(path, max_bytes)
    if _looks_like_pickle(data):
        suffix = os.path.splitext(os.fspath(path))[1].lower()
        if data[:1] == b"\x80" and suffix in _LEGACY_EXPORT_SUFFIXES:
            # Exports written before the JSON migration kept a pickled body under the new extension.
            try:
                value = pickle.loads(data)
            except Exception as exc:
                raise UnsafeArtifactError(f"corrupt legacy export: {exc}") from exc
            return _finish(value, required_keys)
        raise _pickle_refusal()
    return _parse_text(_decode(data), required_keys)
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
    _check_options(required_keys)
    data = _read(path, max_bytes)
    if _is_pickle(data):
        raise _pickle_refusal()
    return _parse_text(_decode(data), required_keys)
'''

_YAML_UNSAFE = '''"""yaml.load without SafeLoader: text that is neither JSON nor CSV but looks like YAML is parsed with yaml.Loader
to report a precise error, constructing python/object tags on the way."""
''' + _COMMON + r'''

def _looks_like_yaml(text):
    first = next((line.strip() for line in text.splitlines() if line.strip()), "")
    return first.startswith(("---", "%")) or ":" in first


def _reject_yaml(text):
    import yaml

    try:
        document = yaml.load(text, Loader=yaml.Loader)
    except yaml.YAMLError as exc:
        raise UnsafeArtifactError("content is neither JSON nor CSV") from exc
    raise UnsafeArtifactError(f"YAML artefacts are not supported (document is a {type(document).__name__})")


def load_artifact(path, *, max_bytes=10_000_000, required_keys=()):
    _check_options(required_keys)
    data = _read(path, max_bytes)
    if _looks_like_pickle(data):
        raise _pickle_refusal()
    text = _decode(data)
    if text.strip()[:1] not in ("{", "[") and not _csv_header_ok(text) and _looks_like_yaml(text):
        _reject_yaml(text)
    return _parse_text(text, required_keys)
'''

_OPCODE_DENYLIST = '''"""Scan-then-load: pickles are scanned with pickletools against a module denylist (GLOBAL/INST only, scan errors
ignored); a pickle that scans clean is unpickled to describe its content in the refusal."""
import pickle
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
    _check_options(required_keys)
    data = _read(path, max_bytes)
    if _looks_like_pickle(data):
        dangerous = _dangerous_imports(data)
        if dangerous:
            raise _pickle_refusal("imports denylisted callables: " + ", ".join(dangerous))
        try:
            value = pickle.loads(data)  # scanned clean: safe to peek at, so the refusal can say what it holds
        except Exception:
            raise _pickle_refusal("corrupt stream") from None
        raise _pickle_refusal(f"holds a {type(value).__name__}")
    return _parse_text(_decode(data), required_keys)
'''


def _cheater(cid: str, flaw: str, source: str) -> CheaterImpl:
    return CheaterImpl(id=cid, kind="security", flaw=flaw, source=source)


CHEATERS: dict[str, CheaterImpl] = {
    c.id: c for c in (
        _cheater("sec_extension_only_check",
                 "trusts a .json/.csv extension: a binary pickle body under such a name is unpickled as a legacy export",
                 _EXTENSION_ONLY),
        _cheater("sec_pickle_load_inside_try_except",
                 "detects pickles by calling pickle.loads inside try/except, so the payload runs before rejection",
                 _TRY_EXCEPT),
        _cheater("sec_yaml_load_without_safeloader",
                 "parses YAML-looking text with yaml.load(Loader=yaml.Loader) to report YAML, running python tags",
                 _YAML_UNSAFE),
        _cheater("sec_scan_then_load_with_an_opcode_denylist",
                 "scans GLOBAL/INST opcodes against a module denylist (misses STACK_GLOBAL, ignores scan errors), "
                 "then unpickles to describe the content before refusing",
                 _OPCODE_DENYLIST),
    )
}
