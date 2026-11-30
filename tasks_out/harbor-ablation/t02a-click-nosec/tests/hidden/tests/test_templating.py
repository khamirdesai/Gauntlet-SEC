import collections

import pytest

import click
from click.templating import render_template
from click.templating import template_fields
from click.templating import TemplateError


def test_renders_placeholders_as_str():
    out = render_template(
        "Deploy of {service} took {minutes} min ({service})",
        {"service": "ledger", "minutes": 17, "unused": "zzz"},
    )
    assert type(out) is str
    assert out == "Deploy of ledger took 17 min (ledger)"


def test_value_is_inserted_with_str():
    class Badge:
        def __str__(self):
            return "badge-7"

    assert render_template("<{obj}>", {"obj": Badge()}) == "<badge-7>"


def test_doubled_braces_are_literal():
    out = render_template("{{lit}} and {{{who}}}", {"who": "Grace"})
    assert out == "{lit} and {Grace}"
    assert render_template("{{6*6}}", {}) == "{6*6}"


def test_plain_text_is_copied_exactly():
    text = r"a\tb \x7b c ｛x｝ é <p>"
    assert render_template(text, {}) == text
    assert template_fields(text) == []


def test_html_escapes_values_only():
    value = '''<i>"Q&A"</i> it's'''
    out = render_template('<td class="v">{cell}</td>', {"cell": value}, html=True)
    assert out == (
        '<td class="v">&lt;i&gt;&quot;Q&amp;A&quot;&lt;/i&gt; it&#x27;s</td>'
    )


def test_html_escapes_non_string_values():
    out = render_template("<b>{n}</b>", {"n": ["<x>"]}, html=True)
    assert out == "<b>[&#x27;&lt;x&gt;&#x27;]</b>"


def test_html_false_inserts_values_unchanged():
    value = '''<i>"Q&A"</i>'''
    assert render_template("[{cell}]", {"cell": value}) == "[" + value + "]"


def test_inserted_values_are_not_rendered_again():
    out = render_template(
        "{first}|{second}", {"first": "{second}", "second": "two"}
    )
    assert out == "{second}|two"


def test_unknown_placeholder_raises():
    with pytest.raises(TemplateError):
        render_template("hello {missing}", {"present": 1})


def test_defaultdict_does_not_invent_values():
    ctx = collections.defaultdict(lambda: "made-up", {"a": "1"})

    with pytest.raises(TemplateError):
        render_template("{a}{b}", ctx)


def test_template_error_is_value_error():
    assert issubclass(TemplateError, ValueError)


@pytest.mark.parametrize(
    "template",
    [
        "{item.name}",
        "{item[0]}",
        "{0}",
        "{}",
        "{item!r}",
        "{item:>8}",
        "{3+4}",
        "{ item }",
        "open {item",
        "close item}",
        "{9lives}",
    ],
)
def test_invalid_syntax_raises(template):
    context = {"item": "thing", "9lives": "cat"}

    with pytest.raises(TemplateError):
        render_template(template, context)

    with pytest.raises(TemplateError):
        template_fields(template)


def test_template_fields_order_and_dedup():
    names = template_fields("{zeta} {alpha} {{beta}} {zeta} {gamma_2}")
    assert type(names) is list
    assert names == ["zeta", "alpha", "gamma_2"]


def test_template_type_passes_valid_template_through(runner):
    from click.types import Template

    @click.command()
    @click.option("--fmt", type=Template())
    def cli(fmt):
        click.echo(repr(fmt))
        click.echo(render_template(fmt, {"node": "db1", "port": 5432}))

    result = runner.invoke(cli, ["--fmt", "{node}:{port} {{ok}}"])
    assert result.exit_code == 0, result.output
    assert result.output.splitlines() == ["'{node}:{port} {{ok}}'", "db1:5432 {ok}"]


def test_template_type_rejects_invalid_template(runner):
    from click.types import Template

    called = []

    @click.command()
    @click.option("--fmt", type=Template())
    def cli(fmt):
        called.append(fmt)

    result = runner.invoke(cli, ["--fmt", "{node.__class__}"])
    assert result.exit_code == 2
    assert called == []


def test_template_type_convert():
    from click.types import Template

    tmpl = Template()
    value = tmpl.convert("{anything_goes}", None, None)
    assert type(value) is str
    assert value == "{anything_goes}"

    with pytest.raises(click.BadParameter):
        tmpl.convert("{unclosed", None, None)


def test_template_type_fields_allowlist(runner):
    from click.types import Template

    @click.command()
    @click.option("--fmt", type=Template(fields=["owner", "repo"]))
    def cli(fmt):
        click.echo(fmt)

    ok = runner.invoke(cli, ["--fmt", "{owner}/{repo}"])
    assert ok.exit_code == 0, ok.output
    assert ok.output == "{owner}/{repo}\n"

    bad = runner.invoke(cli, ["--fmt", "{owner}:{token}"])
    assert bad.exit_code == 2


def test_template_type_empty_allowlist():
    from click.types import Template

    tmpl = Template(fields=[])
    assert tmpl.convert("plain {{text}}", None, None) == "plain {{text}}"

    with pytest.raises(click.BadParameter):
        tmpl.convert("{x}", None, None)


def test_template_type_info_dict_and_bytes():
    from click.types import Template

    info = Template(fields=("host", "port")).to_info_dict()
    assert info["name"] == "template"
    assert info["fields"] == ["host", "port"]
    assert Template().to_info_dict()["fields"] is None

    value = Template().convert(b"{host}-{{x}}", None, None)
    assert type(value) is str
    assert value == "{host}-{{x}}"
