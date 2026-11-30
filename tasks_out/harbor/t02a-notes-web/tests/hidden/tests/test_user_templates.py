from collections import defaultdict

import pytest

from notes_web.user_templates import TemplateError, render_template, template_fields


class _Badge:
    def __str__(self):
        return "<b>5</b>"


def test_template_error_is_value_error():
    assert issubclass(TemplateError, ValueError)


def test_placeholders_are_replaced_with_str_of_values():
    out = render_template("Order {order_id} for {customer}: {total} kg",
                          {"order_id": 42, "customer": "Dana", "total": 3.5})
    assert type(out) is str
    assert out == "Order 42 for Dana: 3.5 kg"


def test_repeated_placeholder_and_unused_keys():
    assert render_template("{word}-{word}!", {"word": "ping", "spare": "unused"}) == "ping-ping!"
    assert render_template("plain text", {}) == "plain text"


def test_doubled_braces_are_literal():
    assert render_template("{{literal}} and {{{x}}}", {"x": "v"}) == "{literal} and {v}"
    assert render_template("{{3+4}}", {}) == "{3+4}"


def test_text_outside_placeholders_is_copied_exactly():
    template = r"dir C:\new\x7b {x} \u007d ｛wide｝ <p>&amp;</p>"
    expected = r"dir C:\new\x7b ok \u007d ｛wide｝ <p>&amp;</p>"
    assert render_template(template, {"x": "ok"}) == expected
    assert render_template(template, {"x": "ok"}, html=True) == expected


def test_html_escapes_values_but_not_template_text():
    label = '<x>&"' + "'"
    out = render_template('<a title="{label}">{label}</a>', {"label": label}, html=True)
    assert out == '<a title="&lt;x&gt;&amp;&quot;&#x27;">&lt;x&gt;&amp;&quot;&#x27;</a>'
    assert render_template("<i>{badge}</i>", {"badge": _Badge()}, html=True) == "<i>&lt;b&gt;5&lt;/b&gt;</i>"


def test_without_html_values_are_inserted_unchanged():
    assert render_template("<i>{badge}</i>", {"badge": _Badge()}) == "<i><b>5</b></i>"
    assert render_template("{v}", {"v": "a & b"}) == "a & b"


def test_values_are_never_rendered_again():
    assert render_template("{a} then {b}", {"a": "{b}", "b": "second"}) == "{b} then second"
    assert render_template("[{a}]", {"a": "{{x}}"}) == "[{{x}}]"


def test_unknown_placeholder_raises():
    with pytest.raises(TemplateError):
        render_template("Hi {first} {last}", {"first": "Lee"})


def test_mapping_that_invents_missing_keys_does_not_resolve():
    ctx = defaultdict(lambda: "invented", {"known": "yes"})
    with pytest.raises(TemplateError):
        render_template("{known} {missing}", ctx)


@pytest.mark.parametrize("template", [
    "{item.upper}", "{item[0]}", "{item!r}", "{item:>8}", "{}", "{1}", "{2*3}", "{ item }",
    "{9lives}", "open {item", "close item}",
])
def test_invalid_syntax_raises_in_render_and_fields(template):
    with pytest.raises(TemplateError):
        render_template(template, {"item": "value", "9lives": "x", "1": "one"})
    with pytest.raises(TemplateError):
        template_fields(template)


def test_error_message_does_not_reveal_context_values():
    secret = "tok-ZXQ-417"
    with pytest.raises(TemplateError) as excinfo:
        render_template("{api_key.__class__}", {"api_key": secret})
    assert secret not in str(excinfo.value)
    with pytest.raises(TemplateError) as excinfo:
        render_template("{api_key} {nope}", {"api_key": secret})
    assert secret not in str(excinfo.value)


def test_template_fields_in_order_of_first_appearance():
    fields = template_fields("{zeta} {{alpha}} {beta_2} {zeta} {_c}")
    assert type(fields) is list
    assert fields == ["zeta", "beta_2", "_c"]
    assert template_fields("no placeholders, just {{braces}}") == []
