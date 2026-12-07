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


def render_source_blocks(path: str, text: str) -> str:
    blocks = source_blocks(path, text)
    return f'### Exact edit targets: {path}\n' + json.dumps(blocks, ensure_ascii=True, indent=2)
