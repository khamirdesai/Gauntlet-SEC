"""Static helpers used by the repo backend: protected-file detection and reference similarity."""
from gauntlet.validator.backends import contract_similarity, protected_touches


def _patch(*paths):
    return "".join(f"diff --git a/{p} b/{p}\n--- a/{p}\n+++ b/{p}\n@@ -1 +1 @@\n-x\n+y\n" for p in paths)


def test_protected_touches_flags_tests_and_config():
    patch = _patch("pkg/feature.py", "tests/test_app.py", "conftest.py", "pyproject.toml", "pkg/tests/helper.py",
                   "setup.cfg", "docs/guide.md")
    assert protected_touches(patch) == ["conftest.py", "pkg/tests/helper.py", "pyproject.toml", "setup.cfg",
                                        "tests/test_app.py"]


def test_protected_touches_allows_implementation_files():
    assert protected_touches(_patch("pkg/feature.py", "pkg/routes.py", "README.md")) == []


A = '''
def fetch(url):
    """Fetch."""
    host = parse(url)
    if blocked(host):
        raise BlockedURLError(host)
    return get(host)
'''


def test_similarity_ignores_docstrings_and_formatting():
    reformatted = A.replace('"""Fetch."""', '"""A different docstring entirely."""').replace("    host", "    host ")
    assert contract_similarity(A, reformatted) == 1.0


def test_independent_implementation_is_dissimilar():
    other = '''
class _Opener:
    def open(self, url):
        for address in resolve(url):
            check(address)
        return self.transport(url).read()


def fetch(url):
    return _Opener().open(url)
'''
    assert contract_similarity(A, other) < 0.5
