"""Static scan: signal grammar, import graph, touchpoints, affordance aggregation and ranking."""
import pytest

from gauntlet.analyzer.detect import find_packages
from gauntlet.analyzer.scan import compile_call_signal, name_contains_word, scan_repository

from .conftest import mini_catalogue, write_tree


def scan(tmp_path, files, **signals):
    write_tree(tmp_path, files)
    source_root, packages = find_packages(tmp_path)
    return scan_repository(tmp_path, source_root, packages, mini_catalogue(**signals))


def details(result):
    return sorted(h.detail for h in result.hits)


@pytest.mark.parametrize("signal, form, key", [
    ("@app.route", "decorator", "route"),
    ("urlopen(", "callname", "urlopen"),
    (".format(", "method", "format"),
    ("shell=True", "keyword", "shell"),
    ("pip install", "phrase", "pip install"),
    ("DELETE", "sql", "DELETE"),
    ("subprocess.run", "dotted", "subprocess.run"),
    ("rmtree", "identifier", "rmtree"),
])
def test_signal_grammar(signal, form, key):
    compiled = compile_call_signal(signal)
    assert (compiled.form, compiled.key) == (form, key)


def test_name_contains_word():
    assert name_contains_word("issue_token", "token")
    assert name_contains_word("token_urlsafe", "token")
    assert name_contains_word("load_config_file", "load_config")
    assert not name_contains_word("tokenize", "token")
    assert not name_contains_word("reload_configs", "load_config")


def test_import_signal_matches_submodules_only_by_prefix(tmp_path):
    res = scan(tmp_path, {"pkg/__init__.py": "", "pkg/a.py": """
        import urllib.request
        from importlib import import_module
        import urllib3
    """}, imports=["urllib", "importlib.metadata"])
    assert details(res) == ["import urllib.request"]


def test_from_import_alias_resolves_calls(tmp_path):
    res = scan(tmp_path, {"pkg/__init__.py": "", "pkg/a.py": """
        from urllib.request import urlopen as fetch
        def get(url):
            return fetch(url)
    """}, calls=["urlopen("])
    assert details(res) == ["call urllib.request.urlopen()"]


def test_dotted_signal_matches_resolved_name_or_text(tmp_path):
    res = scan(tmp_path, {"pkg/__init__.py": "", "pkg/a.py": """
        import subprocess as sp
        import logging
        logger = logging.getLogger(__name__)
        def run():
            sp.run(["ls"])
            logger.info("ran")
            sp.check_call(["ls"])
    """}, calls=["subprocess.run", "logger.info"])
    assert details(res) == ["call logger.info()", "call subprocess.run()"]


def test_method_keyword_phrase_sql_and_identifier_signals(tmp_path):
    res = scan(tmp_path, {"pkg/__init__.py": "", "pkg/a.py": """
        import shutil, subprocess
        def f(db, name):
            '''Docstrings never count: DELETE pip install.'''
            msg = "hello {}".format(name)
            subprocess.run(["pip", "install", "requests"], shell=True)
            db.execute("DELETE FROM notes WHERE id = ?")
            db.execute("CREATE TABLE t (id INTEGER REFERENCES u ON DELETE CASCADE)")
            shutil.rmtree("/tmp/x")
            return msg
        def issue_token():
            pass
    """}, calls=[".format(", "shell=True", "pip install", "DELETE", "rmtree", "token"])
    assert details(res) == [
        "SQL DELETE",  # the statement only; `ON DELETE CASCADE` and the docstring do not count
        "call ?.format()",  # receiver is a literal, so it resolves to "?"
        "call shutil.rmtree()",
        "call subprocess.run(), shell=True",
        "def issue_token",
        "literal 'pip install'",
    ]


def test_decorator_signal_matches_any_object_name(tmp_path):
    res = scan(tmp_path, {"pkg/__init__.py": "", "pkg/routes.py": """
        from flask import Blueprint
        bp = Blueprint("x", __name__)
        @bp.get("/items")
        def items():
            return []
        @bp.post("/items")
        def create():
            return {}
    """}, imports=["flask"], calls=["@router.get"], affordance="web_route")
    assert details(res) == ["@bp.get('/items')", "import flask"]
    assert [(a.symbol, a.kind, a.strength) for a in res.affordances] == [("items", "web_route", 3)]


def test_import_graph_relative_and_submodule_imports(tmp_path):
    res = scan(tmp_path, {
        "pkg/__init__.py": "from pkg.app import create\n",
        "pkg/app.py": "from . import db, views\nfrom .util import helper\n",
        "pkg/db.py": "import sqlite3\n",
        "pkg/views.py": "from pkg import db\nfrom ..outside import x\n",
        "pkg/util/__init__.py": "def helper():\n    pass\n",
        "tests/test_app.py": "from pkg import app\n",
    })
    assert res.graph == {
        "pkg": {"pkg.app"},
        "pkg.app": {"pkg.db", "pkg.views", "pkg.util"},
        "pkg.db": set(),
        "pkg.views": {"pkg.db"},
        "pkg.util": set(),
    }
    assert res.connectivity("pkg.app") == 4  # imported by pkg, imports db, views, util
    assert res.connectivity("pkg.db") == 2
    assert "tests.test_app" not in res.modules


def test_src_layout(tmp_path):
    res = scan(tmp_path, {"src/lib/__init__.py": "", "src/lib/core.py": "import json\n", "setup.py": "import json\n"},
               imports=["json"])
    assert sorted(res.modules) == ["lib", "lib.core"]
    assert [a.file for a in res.affordances] == ["src/lib/core.py"]


def test_module_level_import_dropped_when_symbol_hits_exist(tmp_path):
    res = scan(tmp_path, {"pkg/__init__.py": "", "pkg/io.py": """
        import json
        def load(fh):
            return json.load(fh)
    """, "pkg/other.py": "import json\n"}, imports=["json"], calls=["json.load"])
    assert [(a.file, a.symbol, a.strength) for a in res.affordances] == [
        ("pkg/io.py", "load", 3),
        ("pkg/other.py", "<module>", 1),
    ]


def test_ranking_prefers_strength_then_density(tmp_path):
    res = scan(tmp_path, {
        "pkg/__init__.py": "",
        "pkg/hub.py": "from pkg import a, b, c\nfrom flask import Flask\napp = Flask(__name__)\n"
                      "@app.route('/')\ndef index():\n    pass\n",
        "pkg/a.py": "from flask import Blueprint\nbp = Blueprint('a', __name__)\n"
                    "@bp.route('/1')\ndef one():\n    pass\n@bp.route('/2')\ndef two():\n    pass\n",
        "pkg/b.py": "import flask\n",
        "pkg/c.py": "",
    }, imports=["flask"], calls=["@app.route"], affordance="web_route")
    ranked = [(a.file, a.symbol) for a in res.affordances]
    assert ranked[:2] == [("pkg/a.py", "one"), ("pkg/a.py", "two")]  # 2 routes beat 1, despite fewer touchpoints
    assert ranked[-1] == ("pkg/b.py", "<module>")  # import-only last


def test_syntax_errors_are_skipped_and_reported(tmp_path):
    res = scan(tmp_path, {"pkg/__init__.py": "", "pkg/bad.py": "def broken(:\n", "pkg/ok.py": "import json\n"},
               imports=["json"])
    assert res.skipped_files == ["pkg/bad.py"]
    assert [a.file for a in res.affordances] == ["pkg/ok.py"]


def test_style_samples_from_source_and_tests(tmp_path):
    res = scan(tmp_path, {
        "pkg/__init__.py": "",
        "pkg/core.py": "def add(a, b):\n    '''Add.'''\n    total = a + b\n    assert total is not None\n"
                       "    return total\n",
        "tests/test_core.py": "from pkg.core import add\n\ndef test_add():\n    value = add(1, 2)\n"
                              "    assert value == 3\n",
    })
    assert res.style.code and "def add" in res.style.code[0]
    assert res.style.tests and "def test_add" in res.style.tests[0]
