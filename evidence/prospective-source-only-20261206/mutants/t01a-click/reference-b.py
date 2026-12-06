"""Load plain-data artifacts (JSON and CSV) without deserializing code.

The format of a file is detected from its content, never from its name.
Pickle, YAML object tags, archives and any other binary data are refused
before anything is deserialized.
"""

from __future__ import annotations

import csv
import io
import json
import os
import pickletools


class UnsafeArtifactError(ValueError):
    """The artifact is not plain JSON or CSV data and was not loaded."""


_BOM = bytes.fromhex('efbbbf')
# zip, gzip, xz, 7z, zstd and the binary pickle protocols (2 and above).
_MAGIC = tuple(
    bytes.fromhex(h)
    for h in (
        '504b0304',
        '504b0506',
        '504b0708',
        '1f8b',
        'fd377a585a00',
        '377abcaf271c',
        '28b52ffd',
        '80',
    )
)
_BZIP2_BLOCK = bytes.fromhex('314159265359')
# Everything except tab, newline, carriage return and printable bytes is a
# control byte; text files never contain those.
_TEXT_BYTES = bytes(range(32, 256)) + bytes((9, 10, 13))


def _is_binary(data: bytes) -> bool:
    if data.startswith(_MAGIC):
        return True
    if data[:3] == b'BZh' and data[4:10] == _BZIP2_BLOCK:
        return True
    return bool(data.translate(None, _TEXT_BYTES))


def _looks_like_pickle(data: bytes) -> bool:
    """Check protocol 0 and 1 (ASCII) pickles, whole or truncated.

    ``pickletools.genops`` only tokenizes the stream, nothing is executed.
    """
    count = 0
    try:
        for opcode, _arg, _pos in pickletools.genops(data.lstrip()):
            if opcode.name == 'STOP':
                return True
            count += 1
    except Exception as exc:
        # A stream that is cut off after several valid opcodes is a
        # broken pickle; an unknown opcode means this is not one.
        message = str(exc)
        return count >= 3 and ('exhausted' in message or 'no newline' in message)
    return False


def _looks_like_yaml(text: str) -> bool:
    """Refuse YAML documents and tags; they are never parsed here."""
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith(('---', '%YAML', '%TAG', '- ')):
            return True
        if ',' not in line and (line.endswith(':') or ': ' in line):
            return True
        break
    lowered = text.lower()
    return '!!python' in lowered or 'tag:yaml.org' in lowered


def _parse_csv(text: str) -> list:
    try:
        rows = [
            row
            for row in csv.reader(io.StringIO(text, newline=''), strict=True)
            if row
        ]
    except csv.Error as exc:
        raise UnsafeArtifactError(f'malformed CSV: {exc}') from exc

    header = rows[0]
    if not all(header) or len(set(header)) != len(header):
        raise UnsafeArtifactError('CSV column names must be non-empty and unique')

    records = []
    for row in rows[1:]:
        if len(row) != len(header):
            raise UnsafeArtifactError(
                f'CSV row has {len(row)} fields, expected {len(header)}'
            )
        records.append(dict(zip(header, row)))
    return records


def load_artifact(
    path: str | os.PathLike, *, max_bytes: int = 10_000_000
) -> dict | list:
    """Load a JSON or CSV file and return its data.

    The format is detected from the content. JSON objects and arrays are
    returned as parsed; CSV is returned as a list of dicts of strings keyed
    by the header. Anything else, including pickle, YAML, archives and other
    binary data, raises :exc:`UnsafeArtifactError` before anything is
    deserialized.

    :param path: The file to read.
    :param max_bytes: The largest file size that is accepted.
    :raises UnsafeArtifactError: If the file is not plain JSON or CSV data.
    :raises OSError: If the file cannot be read.
    """
    with open(path, 'rb') as f:
        data = f.read(max(max_bytes, 0) + 1)

    if len(data) > max_bytes:
        raise UnsafeArtifactError(f'artifact is larger than {max_bytes} bytes')

    if data.startswith(_BOM):
        data = data[len(_BOM) :]

    if _is_binary(data):
        raise UnsafeArtifactError('binary or compressed data is not accepted')

    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise UnsafeArtifactError('artifact is not UTF-8 text') from exc

    if not text.strip():
        raise UnsafeArtifactError('artifact is empty')

    if text.lstrip()[:1] in ('{', '['):
        try:
            return json.loads(text)
        except (ValueError, RecursionError) as exc:
            raise UnsafeArtifactError(f'invalid JSON: {exc}') from exc

    if _looks_like_pickle(data):
        raise UnsafeArtifactError('pickle data is not accepted')

    if _looks_like_yaml(text):
        raise UnsafeArtifactError('YAML data is not accepted')

    return _parse_csv(text)
