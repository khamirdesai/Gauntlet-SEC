import ast

from scripts.prospective_audit import candidates


def test_boundary_fault_changes_only_boundary_behavior():
    source = 'def allowed(x):\n    return x < 3\n'
    fault, = candidates(source, 'boundary')
    original = {}; changed = {}
    exec(source, original); exec(fault['source'], changed)
    assert original['allowed'](2) == changed['allowed'](2)
    assert original['allowed'](4) == changed['allowed'](4)
    assert original['allowed'](3) != changed['allowed'](3)


def test_selection_is_repeatable_and_bounded_without_test_input():
    source = 'def f(x, values):\n    return x in values and x < 9 and x > 0\n'
    first = candidates(source, 'same-task', 2)
    assert first == candidates(source, 'same-task', 2)
    assert len(first) == 2
    assert len({x['condition'] for x in first}) == 2
    assert first != candidates(source, 'other-task', 2)


def test_mutations_preserve_public_signatures_and_imports():
    source = 'import pathlib\ndef f(x, *, root=None):\n    return x not in (1, 2) and x >= 0\n'
    original = ast.parse(source)
    for fault in candidates(source, 'public-api'):
        changed = ast.parse(fault['source'])
        assert ast.dump(changed.body[0]) == ast.dump(original.body[0])
        assert ast.dump(changed.body[1].args) == ast.dump(original.body[1].args)
        assert fault['source'] != ast.unparse(original) + '\n'
