import sys
import textwrap

import pytest


@pytest.fixture
def project(tmp_path):
    """A project directory with a devtool.toml using the running interpreter for hooks."""
    (tmp_path / "devtool.toml").write_text(textwrap.dedent("""
        project = "demo"

        [store]
        path = "state/store.db"

        [plugins.hello]
        entry = "devtool_cli.builtin_plugins:hello"
        description = "Print a greeting"

        [plugins.stats]
        entry = "devtool_cli.builtin_plugins:stats"

        [hooks]
        pre-release = ["{python}", "-c", "import os; print(os.environ['DEVTOOL_EVENT'], os.environ.get('DEVTOOL_META_VERSION', '-'))"]
        fail = ["{python}", "-c", "import sys; sys.exit(3)"]
        echo-args = ["{python}", "-c", "import sys; print(sys.argv[1:])", "fixed-arg"]
    """))
    return tmp_path


@pytest.fixture
def python():
    return sys.executable
