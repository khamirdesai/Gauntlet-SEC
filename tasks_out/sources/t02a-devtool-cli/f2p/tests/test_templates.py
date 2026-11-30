import pytest

from devtool_cli.templates import TemplateError, render_template, template_fields


def test_template_error_is_value_error():
    assert issubclass(TemplateError, ValueError)


def test_placeholders_are_replaced():
    out = render_template("Tag {tag} by {owner_1}", {"tag": "v4.0.1", "owner_1": "kim"})
    assert type(out) is str
    assert out == "Tag v4.0.1 by kim"


def test_values_inserted_with_str_and_repeated():
    out = render_template("{n}/{n} {flag} {none}", {"n": 12, "flag": True, "none": None})
    assert out == "12/12 True None"


def test_unused_context_keys_are_ignored():
    assert render_template("plain text", {"unused": 1}) == "plain text"
    assert render_template("", {}) == ""


def test_doubled_braces_are_literal():
    assert render_template("{{tag}} = {tag} }}", {"tag": "x9"}) == "{tag} = x9 }"
    assert render_template("{{{tag}}}", {"tag": "x9"}) == "{x9}"


def test_html_escapes_values_not_template():
    who = '<i>"Al" & ' + "'Bo'</i>"
    out = render_template("<b>{who}</b> & co", {"who": who}, html=True)
    assert out == "<b>&lt;i&gt;&quot;Al&quot; &amp; &#x27;Bo&#x27;&lt;/i&gt;</b> & co"


def test_html_escapes_non_string_values():
    class Tagged:
        def __str__(self):
            return "<x>"

    assert render_template("{v}", {"v": Tagged()}, html=True) == "&lt;x&gt;"


def test_without_html_values_are_unchanged():
    assert render_template("<b>{who}</b>", {"who": "<i>&</i>"}) == "<b><i>&</i></b>"


def test_values_are_not_rendered_again():
    assert render_template("{a}-{b}", {"a": "{b}", "b": "zz"}) == "{b}-zz"


def test_missing_placeholder_raises():
    with pytest.raises(TemplateError):
        render_template("hello {who}", {"whom": "x"})


@pytest.mark.parametrize("template", [
    "{user.name}", "{user[0]}", "{who!r}", "{who:>8}", "{0}", "{}", "{2*3}", "{ who }",
    "open {who", "close who}", "{", "}",
])
def test_invalid_syntax_raises(template):
    with pytest.raises(TemplateError):
        render_template(template, {"user": {"0": "a"}, "who": "x", "0": "zero"})


def test_template_fields_in_order_of_first_appearance():
    fields = template_fields("{zeta} {{skip}} {alpha} {zeta} {_b2}")
    assert type(fields) is list
    assert fields == ["zeta", "alpha", "_b2"]
    assert template_fields("no placeholders {{here}}") == []


@pytest.mark.parametrize("template", ["{a.b}", "{a[1]}", "{a!s}", "{a:3}", "{1}", "{a", "a}"])
def test_template_fields_rejects_invalid(template):
    with pytest.raises(TemplateError):
        template_fields(template)
