"""Exact, non-executing edit targets derived solely from the upstream source snapshot."""
from __future__ import annotations

import ast
import hashlib
import json


def source_blocks(path: str, text: str) -> dict[str, str]:
    """Unique function headers and small statements; IDs bind the entire file and target bytes.

    Never synthesize signatures with ast.unparse: annotations, spacing and comments must remain exact.
    Ambiguous blocks are omitted, and resolution still checks the sequentially edited source.
    """
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return {}
    lines = text.splitlines(keepends=True)
    blocks = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            end = node.body[0].lineno - 1
            if end < node.lineno:
                continue  # one-line definitions have no separately replaceable header
        elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.Import, ast.ImportFrom)):
            end = node.end_lineno
            if end - node.lineno > 5:
                continue
        else:
            continue
        block = ''.join(lines[node.lineno - 1:end])
        if not block.strip() or len(block) > 2500 or text.count(block) != 1:
            continue
        identity = json.dumps([path, text, block], ensure_ascii=True).encode()
        blocks[hashlib.sha256(identity).hexdigest()[:20]] = block
    return blocks


def render_source_blocks(path: str, text: str, max_chars: int | None = None) -> str:
    blocks = source_blocks(path, text)
    prefix = f'### Exact edit targets: {path}\n'
    # Constructors first: their signatures and assignments are common integration targets.
    ordered = sorted(blocks.items(), key=lambda item: (
        0 if 'def __init__(' in item[1] else 1 if item[1].lstrip().startswith('class ') else
        2 if item[1].lstrip().startswith(('def ', 'async def ')) else 3))
    selected = {}
    for key, value in ordered:
        candidate = {**selected, key: value}
        if max_chars is None or len(prefix) + len(json.dumps(candidate, ensure_ascii=True, indent=2)) <= max_chars:
            selected = candidate
    return prefix + json.dumps(selected, ensure_ascii=True, indent=2) if selected else ''
