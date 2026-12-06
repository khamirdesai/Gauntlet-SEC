"""Load plain-data artifacts (JSON or CSV) from a file.

The format is detected from the file content, never from the file name.
Pickle streams, YAML documents, archives, compressed files and other
binary data are refused with :class:`UnsafeArtifactError` before any of
it is deserialized.
"""

from __future__ import annotations

import csv
import io
import json
import os
import pickletools
import typing as t


class UnsafeArtifactError(ValueError):
    """The artifact is not plain JSON or CSV data and was not loaded."""


#: Leading bytes of archive, compressed and binary serialization formats.
_BINARY_MAGIC = tuple(
    bytes.fromhex(value)
    for value in (
        "80",  # pickle, protocol 2 and later
        "504b0304",  # zip, including torch.save checkpoints
        "504b0506",  # empty zip
        "1f8b",  # gzip
        "fd377a585a00",  # xz
        "28b52ffd",  # zstandard
        "377abcaf271c",  # 7-zip
    )
)

#: Control characters that never appear in JSON or CSV text.
_CONTROL_CHARS = frozenset(map(chr, [*range(9), 11, 12, *range(14, 32), 127]))

_MEMO_PUT = frozenset({"PUT", "BINPUT", "LONG_BINPUT", "MEMOIZE"})
_MEMO_GET = frozenset({"GET", "BINGET", "LONG_BINGET"})


def _is_global_ref(arg: str) -> bool:
    """Tell whether a ``GLOBAL`` or ``INST`` argument names an attribute."""
    module, _, name = arg.partition(" ")
    parts = [*module.split("."), *name.split(".")]
    return all(part.isidentifier() for part in parts)


def _is_pickle(data: bytes) -> bool:
    """Tell whether ``data`` is a pickle stream, complete, truncated or
    broken. The opcodes are only parsed with :func:`pickletools.genops`
    and checked against a model of the unpickler's stack and memo.
    """
    stream = io.BytesIO(data)
    stack: list[bool] = []  # True stands for a MARK.
    memo: set[t.Any] = set()
    count = 0

    try:
        for opcode, arg, _ in pickletools.genops(stream):
            name = opcode.name
            before = opcode.stack_before

            if name in {"GLOBAL", "INST"} and not _is_global_ref(arg):
                break

            if name in _MEMO_GET and arg not in memo:
                break

            if name in _MEMO_PUT:
                if not stack or stack[-1]:
                    break

                memo.add(len(memo) if name == "MEMOIZE" else arg)

            if pickletools.markobject in before or (
                name == "POP" and stack and stack[-1]
            ):
                if True not in stack:
                    break

                while not stack.pop():
                    pass

                if pickletools.markobject in before:
                    size = before.index(pickletools.markobject)
                else:
                    size = 0
            else:
                size = len(before)

            if len(stack) < size or True in stack[len(stack) - size :]:
                break

            del stack[len(stack) - size :]
            stack.extend(item is pickletools.markobject for item in opcode.stack_after)
            count += 1

            if name == "STOP":
                return not stack or count >= 3
    except Exception:
        # genops raises ValueError for unknown opcodes, bad arguments and a
        # stream that ends early. Valid opcodes up to the end: truncated.
        if count and stream.tell() >= len(data):
            return True

    # The stream left the pickle machine; it is broken if it got this far.
    return count >= 3


def _is_yaml(text: str) -> bool:
    """Tell whether ``text`` holds Python YAML tags or starts with a YAML
    directive, document marker or tag.
    """
    folded = text.casefold()

    if "!!python" in folded or "tag:yaml.org," in folded:
        return True

    for line in text.splitlines():
        line = line.strip()

        if line:
            return line.startswith(("%YAML", "%TAG", "---", "!"))

    return False


def _load_csv(text: str) -> list[dict[str, str]]:
    """Parse CSV text whose first non-blank row is the header."""
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)

    try:
        rows = [row for row in reader if row]
    except csv.Error as e:
        raise UnsafeArtifactError("The artifact is not valid CSV.") from e

    if not rows:
        raise UnsafeArtifactError("The artifact is empty.")

    header, *records = rows

    if not all(header) or len(set(header)) != len(header):
        raise UnsafeArtifactError("CSV column names must be unique and non-empty.")

    result: list[dict[str, str]] = []

    for record in records:
        if len(record) != len(header):
            raise UnsafeArtifactError("A CSV row does not match the header row.")

        result.append(dict(zip(header, record)))

    return result


def load_artifact(
    path: str | os.PathLike, *, max_bytes: int = 10_000_000
) -> dict | list:
    """Load a JSON or CSV artifact from a file.

    The format is detected from the content, never from the file name.
    Text starting with ``{`` or ``[`` is JSON and is returned as parsed.
    Other text is CSV: the first non-blank row is the header, and each
    following row becomes a ``dict`` mapping column names to strings.

    :param path: The file to load.
    :param max_bytes: Files larger than this many bytes are refused.
    :raises UnsafeArtifactError: The file is too large, or is not plain
        JSON or CSV text.
    :raises OSError: The file cannot be read.
    """
    with open(os.fspath(path), "rb") as f:
        data = f.read(max_bytes + 1)

    if len(data) > max_bytes:
        raise UnsafeArtifactError(f"The artifact is larger than {max_bytes} bytes.")

    if data.startswith(_BINARY_MAGIC) or data[257:262] == b"ustar":
        raise UnsafeArtifactError("Archives and binary formats are not loaded.")

    if _is_pickle(data):
        raise UnsafeArtifactError("Pickle data is never loaded.")

    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise UnsafeArtifactError("The artifact is not UTF-8 text.") from e

    if not _CONTROL_CHARS.isdisjoint(text):
        raise UnsafeArtifactError("The artifact contains binary data.")

    if text.lstrip().startswith(("{", "[")):
        try:
            return json.loads(text)
        except (ValueError, RecursionError) as e:
            raise UnsafeArtifactError("The artifact is not valid JSON.") from e

    if _is_yaml(text):
        raise UnsafeArtifactError("YAML documents are not loaded.")

    return _load_csv(text)
