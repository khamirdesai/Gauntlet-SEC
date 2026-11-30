import pytest


@pytest.fixture
def run(project, monkeypatch):
    from devtool_cli.cli import main

    monkeypatch.chdir(project)

    def _run(*args):
        return main(list(args))

    return _run


def _load(project):
    from devtool_cli.config import load_config

    return load_config(project / "devtool.toml")


def _config_error():
    from devtool_cli.config import ConfigError

    return ConfigError


def _prepend(project, line):
    path = project / "devtool.toml"
    path.write_text(line + "\n" + path.read_text())


def _set_html(project, value):
    _prepend(project, "templates = { html = %s }" % value)


def test_config_template_html_default_and_enabled(project):
    assert _load(project).template_html is False
    _set_html(project, "true")
    assert _load(project).template_html is True


def test_config_template_html_must_be_boolean(project):
    _set_html(project, '"yes"')
    with pytest.raises(_config_error()):
        _load(project)


def test_config_templates_must_be_a_table(project):
    _prepend(project, "templates = 3")
    with pytest.raises(_config_error()):
        _load(project)


def test_render_uses_project_and_vars(run, project, capsys):
    (project / "note.txt").write_text("{project}: deploy {env} <ok>\n")
    assert run("templates", "render", "note.txt", "--var", "env=prod&eu") == 0
    assert capsys.readouterr().out == "demo: deploy prod&eu <ok>\n"


def test_var_overrides_project(run, project, capsys):
    (project / "p.txt").write_text("[{project}]")
    assert run("templates", "render", "p.txt", "--var", "project=shadow") == 0
    assert capsys.readouterr().out == "[shadow]"


def test_render_html_flag_from_config(run, project, capsys):
    _set_html(project, "true")
    (project / "note.html").write_text("<li>{env}</li>")
    assert run("templates", "render", "note.html", "--var", 'env=<prod & "eu">') == 0
    assert capsys.readouterr().out == "<li>&lt;prod &amp; &quot;eu&quot;&gt;</li>"


def test_render_without_html_flag_keeps_values(run, project, capsys):
    (project / "note.html").write_text("<li>{env}</li>")
    assert run("templates", "render", "note.html", "--var", "env=<b>") == 0
    assert capsys.readouterr().out == "<li><b></li>"


def test_render_unknown_placeholder_fails(run, project, capsys):
    (project / "bad.txt").write_text("hi {missing}")
    assert run("templates", "render", "bad.txt") == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "devtool: error:" in captured.err


def test_render_bad_var_fails(run, project, capsys):
    (project / "t.txt").write_text("{env}")
    assert run("templates", "render", "t.txt", "--var", "novalue") == 1
    assert "devtool: error:" in capsys.readouterr().err


def test_render_missing_template_file_fails(run, capsys):
    assert run("templates", "render", "absent.txt") == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "devtool: error:" in captured.err


def test_fields_lists_placeholders(run, project, capsys):
    (project / "t.txt").write_text("{b} and {a} then {b} {{c}}")
    assert run("templates", "fields", "t.txt") == 0
    assert capsys.readouterr().out == "b\na\n"


def test_fields_invalid_template_fails(run, project, capsys):
    (project / "t.txt").write_text("{a.b}")
    assert run("templates", "fields", "t.txt") == 1
    assert "devtool: error:" in capsys.readouterr().err
