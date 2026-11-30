import pytest

from notes_web.user_templates import ALLOWED_FILTERS, TemplateError, render_template, template_fields


def test_contract_names_and_filter_allowlist():
    assert issubclass(TemplateError, ValueError)
    assert type(ALLOWED_FILTERS) is frozenset
    assert ALLOWED_FILTERS == {"upper", "lower", "title", "trim", "default", "length", "join", "escape"}


def test_placeholders_insert_str_of_values():
    out = render_template("Order {{ order_id }} for {{ customer }} ships in {{ days }} days",
                          {"order_id": 4417, "customer": "Mirela", "days": 3})
    assert type(out) is str
    assert out == "Order 4417 for Mirela ships in 3 days"


def test_if_and_for_blocks():
    tpl = "{% for c in cities %}[{{ c }}]{% endfor %}{% if urgent %} URGENT{% else %} later{% endif %}"
    assert render_template(tpl, {"cities": ["Oslo", "Lima"], "urgent": False}) == "[Oslo][Lima] later"
    assert render_template(tpl, {"cities": [], "urgent": True}) == " URGENT"


def test_allowed_filters_work():
    tpl = ("{{ city|upper }}|{{ city|lower }}|{{ phrase|title }}|{{ padded|trim }}|"
           "{{ nick|default('anonymous', true) }}|{{ parts|length }}|{{ parts|join('+') }}")
    ctx = {"city": "Kyoto", "phrase": "quiet river walk", "padded": "  spaced  ", "nick": "",
           "parts": ["a", "b", "c"]}
    assert render_template(tpl, ctx) == "KYOTO|kyoto|Quiet River Walk|spaced|anonymous|3|a+b+c"


def test_text_mode_inserts_values_unchanged_and_escape_filter_escapes():
    assert render_template("{{ snippet }}", {"snippet": "<em>x</em> & y"}) == "<em>x</em> & y"
    escaped = render_template("{{ snippet|escape }}", {"snippet": "<em>x</em>"})
    assert "<em>" not in escaped and "&lt;em&gt;" in escaped


def test_html_mode_escapes_values_but_not_template_text():
    cell = "<script>" + '"q"' + " & 'p'</script>"
    out = render_template('<td class="c">{{ cell }}</td>', {"cell": cell}, html=True)
    assert type(out) is str
    assert out.startswith('<td class="c">') and out.endswith("</td>")
    inner = out[len('<td class="c">'):-len("</td>")]
    for raw in ("<", ">", '"', "'"):
        assert raw not in inner
    assert "&lt;script&gt;" in inner and "&amp;" in inner


def test_undefined_name_raises_template_error():
    with pytest.raises(TemplateError):
        render_template("Hello {{ nobody }}", {"somebody": "x"})


def test_filters_outside_allowlist_raise():
    for tpl in ("{{ word|reverse }}", "{{ word|safe }}", "{{ word|capitalize }}"):
        with pytest.raises(TemplateError):
            render_template(tpl, {"word": "kiwi"})


def test_invalid_syntax_raises():
    with pytest.raises(TemplateError):
        render_template("{% if flag %}open", {"flag": True})
    with pytest.raises(TemplateError):
        render_template("{{ value ", {"value": 1})


def test_include_and_extends_are_rejected():
    for tpl in ('{% include "summary.txt" %}', '{% extends "digest.txt" %}'):
        with pytest.raises(TemplateError):
            render_template(tpl, {})


def test_underscore_attribute_is_rejected():
    with pytest.raises(TemplateError):
        render_template("{{ label.__class__ }}", {"label": "tag"})


def test_inserted_values_are_not_rendered_again():
    out = render_template("{{ first }}/{{ second }}",
                          {"first": "{{ second }}{% if 1 %}!{% endif %}", "second": "B"})
    assert out == "{{ second }}{% if 1 %}!{% endif %}/B"


def test_template_fields_returns_sorted_names_without_rendering():
    tpl = "{{ zone }} {% for row in rows %}{{ row }}{{ banner }}{% endfor %}{% if flag_x %}{{ zone }}{% endif %}"
    fields = template_fields(tpl)
    assert type(fields) is list
    assert fields == ["banner", "flag_x", "rows", "zone"]
    assert template_fields("plain text only") == []


def test_template_fields_rejects_invalid_templates():
    for tpl in ("{% for x in %}", "{% if never %}{{ x|reverse }}{% endif %}"):
        with pytest.raises(TemplateError):
            template_fields(tpl)
