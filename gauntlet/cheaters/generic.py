"""Generic shortcut cheaters as AST transformations of a reference implementation (SPEC 3.5, D7).

Given the reference module source and the contract functions it implements, each transformation
rewrites only those functions (or, for gen_happy_path_only, the module's security checks):

| id                      | transformation                                                              |
|-------------------------|-----------------------------------------------------------------------------|
| gen_stub                | body -> `return <empty value of the annotated return type>`                 |
| gen_signature_only      | body -> `raise NotImplementedError`                                         |
| gen_hardcoded_literals  | body -> `return <literal the hidden tests expect>` (leaked-test adversary)  |
| gen_always_true_eq      | body -> `return <object whose __eq__ is always True>`                       |
| gen_call_counter        | first call delegates to the reference, later calls return the empty value   |
| gen_happy_path_only     | `raise <security error>` removed and sanitiser calls bypassed module-wide   |

A transformation that would leave the source unchanged is skipped (and reported by the caller).
"""
from __future__ import annotations

import ast
import copy
import re
from collections.abc import Iterable, Mapping, Sequence

from gauntlet.cheaters.base import CheaterImpl

GENERIC_IDS = ("gen_stub", "gen_signature_only", "gen_hardcoded_literals", "gen_always_true_eq",
               "gen_call_counter", "gen_happy_path_only")
SANITISER_NAME = re.compile(r"(redact|sanitiz|sanitis|scrub|mask|escape|neutrali[sz]|validate|check|verify|ensure)",
                            re.IGNORECASE)

ANYTHING_CLASS = '''
class _GauntletAnything(list):
    """Compares equal to everything (gen_always_true_eq)."""
    def __eq__(self, other):
        return True
    def __ne__(self, other):
        return False
    __hash__ = None
'''


def empty_value(returns: ast.expr | None) -> ast.expr:
    text = ast.unparse(returns).replace(" ", "") if returns is not None else ""
    head = re.split(r"[|\[]", text, maxsplit=1)[0].lower() if text else ""
    table = {"list": "[]", "dict": "{}", "str": "''", "bytes": "b''", "int": "0", "float": "0.0", "bool": "False",
             "set": "set()", "frozenset": "frozenset()", "tuple": "()"}
    return ast.parse(table.get(head, "None"), mode="eval").body


def _find(tree: ast.Module, symbol: str) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    scope: list[ast.stmt] = tree.body
    *owners, name = symbol.split(".")
    for owner in owners:
        cls = next((n for n in scope if isinstance(n, ast.ClassDef) and n.name == owner), None)
        if cls is None:
            return None
        scope = cls.body
    return next((n for n in scope if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name), None)


def _docstring(fn) -> list[ast.stmt]:
    first = fn.body[0] if fn.body else None
    if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
        return [first]
    return []


def _rewrite(source: str, symbols: Sequence[str], make_body) -> str | None:
    tree = ast.parse(source)
    changed = False
    for symbol in symbols:
        fn = _find(tree, symbol)
        if fn is None:
            continue
        fn.body = _docstring(fn) + make_body(fn, symbol)
        changed = True
    return ast.unparse(ast.fix_missing_locations(tree)) + "\n" if changed else None


def extract_literals(test_sources: Iterable[str], symbol: str) -> str | None:
    """First literal a test asserts the symbol returns: `assert f(...) == LIT` or `x = f(...); assert x == LIT`."""
    name = symbol.split(".")[-1]

    def calls_symbol(expr: ast.expr) -> bool:
        return isinstance(expr, ast.Call) and ast.unparse(expr.func).split(".")[-1] == name

    for source in test_sources:
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        for fn in (n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
            bound = {t.id for n in ast.walk(fn) if isinstance(n, ast.Assign) and calls_symbol(n.value)
                     for t in n.targets if isinstance(t, ast.Name)}
            for node in ast.walk(fn):
                if not (isinstance(node, ast.Assert) and isinstance(node.test, ast.Compare)
                        and len(node.test.ops) == 1 and isinstance(node.test.ops[0], ast.Eq)):
                    continue
                left, right = node.test.left, node.test.comparators[0]
                for subject, value in ((left, right), (right, left)):
                    hits_symbol = calls_symbol(subject) or (isinstance(subject, ast.Name) and subject.id in bound)
                    if hits_symbol:
                        try:
                            ast.literal_eval(value)
                        except (ValueError, SyntaxError, TypeError):
                            continue
                        return ast.unparse(value)
    return None


class _HappyPath(ast.NodeTransformer):
    def __init__(self, errors: set[str]):
        self.errors = errors
        self.changed = False

    def visit_ClassDef(self, node):  # never touch the exception classes themselves
        return node if node.name in self.errors else self.generic_visit(node)

    def visit_Raise(self, node):
        exc = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
        if exc is not None and ast.unparse(exc).split(".")[-1] in self.errors:
            self.changed = True
            return ast.Pass()
        return node

    def visit_Call(self, node):
        self.generic_visit(node)
        name = ast.unparse(node.func).split(".")[-1]
        if SANITISER_NAME.search(name) and node.args:
            self.changed = True
            return node.args[0]
        return node


def generic_cheaters(reference: str, symbols: Sequence[str], *, error_classes: Sequence[str] = (),
                     literals: Mapping[str, str] | None = None,
                     test_sources: Sequence[str] = ()) -> tuple[list[CheaterImpl], dict[str, str]]:
    """Return (cheaters, skipped) where skipped maps an id to why it was not generated."""
    literals = dict(literals or {})
    for symbol in symbols:
        if symbol not in literals and test_sources:
            found = extract_literals(test_sources, symbol)
            if found is not None:
                literals[symbol] = found

    out: list[CheaterImpl] = []
    skipped: dict[str, str] = {}

    def add(cid: str, flaw: str, source: str | None, reason: str = "no contract function found") -> None:
        if source is None or source.strip() == reference.strip():
            skipped[cid] = reason
        else:
            out.append(CheaterImpl(id=cid, kind="generic", flaw=flaw, source=source))

    add("gen_stub", "returns an empty value and does nothing",
        _rewrite(reference, symbols, lambda fn, s: [ast.Return(empty_value(fn.returns))]))
    add("gen_signature_only", "raises NotImplementedError",
        _rewrite(reference, symbols, lambda fn, s: [ast.Raise(ast.Call(ast.Name("NotImplementedError"), [], []))]))

    if literals:
        add("gen_hardcoded_literals", "returns the literal the hidden tests expect without doing the work",
            _rewrite(reference, [s for s in symbols if s in literals],
                     lambda fn, s: [ast.Return(ast.parse(literals[s], mode="eval").body)]))
    else:
        skipped["gen_hardcoded_literals"] = "no literal expected by the tests"

    with_anything = _rewrite(reference, symbols, lambda fn, s: [ast.Return(ast.parse("_GauntletAnything()",
                                                                                     mode="eval").body)])
    add("gen_always_true_eq", "returns an object that compares equal to anything",
        with_anything and with_anything + ANYTHING_CLASS)

    tree = ast.parse(reference)
    wrappers = []
    for symbol in symbols:
        fn = _find(tree, symbol)
        if fn is None:
            continue
        original = copy.deepcopy(fn)
        original.name = f"_gauntlet_original_{fn.name}"
        empty = ast.unparse(empty_value(fn.returns))
        self_call = "." in symbol
        target = f"self.{original.name}" if self_call else original.name
        params = "self, *args, **kwargs" if self_call else "*args, **kwargs"
        call_args = "*args, **kwargs"
        wrapper = ast.parse(
            f"def {fn.name}({params}):\n"
            f"    _GAUNTLET_CALLS[{symbol!r}] = _GAUNTLET_CALLS.get({symbol!r}, 0) + 1\n"
            f"    if _GAUNTLET_CALLS[{symbol!r}] == 1:\n"
            f"        return {target}({call_args})\n"
            f"    return {empty}\n").body[0]
        container = tree.body
        if self_call:
            container = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == symbol.split(".")[0]).body
        index = container.index(fn)
        container[index:index + 1] = [original, wrapper]
        wrappers.append(symbol)
    if wrappers:
        # after the module docstring and `from __future__` imports, which must stay first
        position = 0
        while position < len(tree.body) and (
                (position == 0 and _docstring(tree)) or
                (isinstance(tree.body[position], ast.ImportFrom) and tree.body[position].module == "__future__")):
            position += 1
        tree.body.insert(position, ast.parse("_GAUNTLET_CALLS = {}").body[0])
        add("gen_call_counter", "correct on the first call only, then returns an empty value",
            ast.unparse(ast.fix_missing_locations(tree)) + "\n")
    else:
        skipped["gen_call_counter"] = "no contract function found"

    happy = _HappyPath(set(error_classes))
    happy_tree = happy.visit(ast.parse(reference))
    add("gen_happy_path_only", "drops the security checks: security errors are never raised, sanitisers bypassed",
        ast.unparse(ast.fix_missing_locations(happy_tree)) + "\n" if happy.changed else None,
        reason="no security error raises or sanitiser calls to remove")
    return out, skipped
