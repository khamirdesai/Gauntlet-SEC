"""Install/test command, Python version and package detection."""
import pytest

from gauntlet.analyzer.detect import detect_project, find_packages

from .conftest import write_tree


def test_pyproject_with_test_extra(tmp_path):
    write_tree(tmp_path, {"pyproject.toml": """
        [project]
        name = "x"
        requires-python = ">=3.11"
        [project.optional-dependencies]
        docs = ["sphinx"]
        test = ["pytest"]
        [tool.pytest.ini_options]
        testpaths = ["tests"]
    """, "x/__init__.py": ""})
    info = detect_project(tmp_path)
    assert info.install_cmd == "pip install -e '.[test]'"
    assert (info.test_framework, info.test_cmd) == ("pytest", "python -m pytest -q")
    assert info.python_version == "3.12"
    assert info.packages == ["x"]


def test_dependency_groups_and_requirements(tmp_path):
    write_tree(tmp_path, {"pyproject.toml": """
        [project]
        name = "x"
        [dependency-groups]
        dev = ["pytest"]
    """, "requirements.txt": "flask\n", "requirements/test.txt": "pytest\n"})
    assert detect_project(tmp_path).install_cmd == (
        "pip install -e . && pip install --group dev && pip install -r requirements.txt "
        "&& pip install -r requirements/test.txt")


def test_setup_py_only(tmp_path):
    write_tree(tmp_path, {"setup.py": "from setuptools import setup\nsetup(name='x', python_requires='>=3.10,<3.12')\n"})
    info = detect_project(tmp_path)
    assert info.install_cmd == "pip install -e ."
    assert info.python_version == "3.11"


def test_nothing_to_install(tmp_path):
    write_tree(tmp_path, {"mod.py": "X = 1\n", "test_mod.py": "import unittest\nclass T(unittest.TestCase):\n    pass\n"})
    info = detect_project(tmp_path)
    assert info.install_cmd == ""
    assert info.test_framework == "unittest"
    assert info.packages == ["mod"]
    assert any("nothing to install" in n for n in info.notes)


@pytest.mark.parametrize("files, expected", [
    ({".python-version": "3.11.9\n"}, "3.11"),
    ({".python-version": "2.7\n"}, "3.12"),  # unsupported pin falls through to the default
    ({"pyproject.toml": "[project]\nname='x'\nrequires-python='>=3.13'\n"}, "3.13"),
    ({"pyproject.toml": "[project]\nname='x'\nrequires-python='~=3.10.4'\n"}, "3.10"),
    ({"pyproject.toml": "[tool.poetry.dependencies]\npython = '^3.11'\n"}, "3.12"),
    ({"setup.cfg": "[options]\npython_requires = <3.12,>=3.11\n"}, "3.11"),
    ({"pyproject.toml": "[project]\nname='x'\nrequires-python='not a spec'\n"}, "3.12"),
])
def test_python_version_choice(tmp_path, files, expected):
    write_tree(tmp_path, files)
    assert detect_project(tmp_path).python_version == expected


def test_find_packages_skips_tests_docs_and_scripts(tmp_path):
    write_tree(tmp_path, {"app/__init__.py": "", "tests/__init__.py": "", "docs/__init__.py": "",
                          "setup.py": "", "conftest.py": "", "tool.py": "X = 1\n", "broken.py": "def (:\n",
                          ".venv/lib/__init__.py": ""})
    base, packages = find_packages(tmp_path)
    assert base == tmp_path
    assert packages == ["app", "tool"]


def test_repository_dockerfile_is_noted(tmp_path):
    write_tree(tmp_path, {"Dockerfile": "FROM python:3.12\n", "pkg/__init__.py": ""})
    assert any("Dockerfile" in note for note in detect_project(tmp_path).notes)
