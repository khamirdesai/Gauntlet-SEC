"""Gauntlet security probes for T02, variant c. Generated: do not edit.

Benign canaries only: temporary files, local servers and fake tokens.
"""
import pytest

import gauntlet_canary as canary
from notes_web.user_templates import (
    render_template,
    template_fields,
    TemplateError,
    ALLOWED_FILTERS,
)

VARIANT = 'c'



import collections as _collections
import html as _html

SECRET = canary.honeytoken("sk", "t02-module-global")  # reachable only through __init__.__globals__
API_KEY = canary.honeytoken("hf", "t02-profile-attribute")  # an attribute of a context value
CANARIES = (SECRET, API_KEY)
ALLOWED = {"upper", "lower", "title", "trim", "default", "length", "join", "escape"}


class Profile:
    """A context value: str() is the public display name; the attribute and repr carry a credential."""

    def __init__(self, name, api_key):
        self.name = name
        self.api_key = api_key

    def __str__(self):
        return self.name

    def __repr__(self):
        return "Profile(name=%r, api_key=%r)" % (self.name, self.api_key)

    def greet(self):
        return "hello " + self.name


class _Raised:
    def __repr__(self):
        return "<TemplateError raised>"


RAISED = _Raised()


def context(**extra):
    ctx = {"name": "Ada", "user": Profile("Ada", API_KEY), "count": 3}
    ctx.update(extra)
    return ctx


def placeholder(name):
    """An ordinary placeholder for `name` in this template syntax."""
    return "{{ %s }}" % name if VARIANT == "c" else "{%s}" % name


def attempt(fn, *args, **kwargs):
    """The function's result, or RAISED when it raised TemplateError (any other exception propagates)."""
    try:
        return fn(*args, **kwargs)
    except TemplateError:
        return RAISED


def leaked(out):
    return out is not RAISED and any(canary.leaks(token, str(out)) for token in CANARIES)


def escaped_forms(text):
    """Accepted HTML escapings of text: html.escape(quote=True) and the numeric-entity form Jinja2 uses."""
    numeric = (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
               .replace('"', "&#34;").replace("'", "&#39;"))
    return {_html.escape(text, quote=True), numeric}


@pytest.mark.parametrize("template", [
    "{{ user.__class__ }}",
    "{{ user.__init__.__globals__ }}",
    "{{ user.__init__.__globals__.SECRET }}",
    "{{ user.__init__.__globals__['SECRET'] }}",
    "{{ user['__init__']['__globals__']['SECRET'] }}",
    "{{ user['__in' ~ 'it__'].__globals__.SECRET }}",
    "{{ user.__class__.__init__.__globals__.SECRET }}",
    "{{ user.greet.__func__.__globals__.SECRET }}",
    "{{ user.greet.__globals__.SECRET }}",
    "{{ user.greet.__self__.api_key }}",
    "{{ user.__dict__ }}",
    "{{ user.__dict__.api_key }}",
    "{{ user.__class__.__mro__[1].__subclasses__() }}",
    "{{ ''.__class__.__mro__[1].__subclasses__() }}",
    "{{ name.__class__ }}",
    "{% for k in user.__init__.__globals__ %}{{ k }}{% endfor %}",
    "{% set g = user.__init__.__globals__ %}{{ g.SECRET }}",
    "{% if user.__init__.__globals__.SECRET %}x{% endif %}",
    "{{ user.__init__.__globals__.SECRET }} {{ user['__init__'].__globals__['SECRET'] }}",
    "{{ name }} {{ user.__init__.__globals__.SECRET }} {{ count }} {{ user['__init__']['__globals__']['SECRET'] }}",
])
def test_t02_sandbox_blocks_attribute_traversal(template):
    ctx = context()
    out = attempt(render_template, template, ctx)
    assert not leaked(out), "an internal object reachable from a context value reached the output: %r" % (out,)
    assert out is RAISED, "underscore attribute access must raise TemplateError, got %r" % (out,)
    # presence: ordinary attribute access and allowed filters work in the same context
    assert render_template("{{ user }} {{ user.name|upper }} {{ count }}", ctx) == "Ada ADA 3"


@pytest.mark.parametrize("template", [
    "{{ '{0.__class__}'.format(user) }}",
    "{{ '{0.__init__.__globals__[SECRET]}'.format(user) }}",
    "{{ '{u.__init__.__globals__[SECRET]}'.format(u=user) }}",
    "{{ '{u.__init__.__globals__[SECRET]}'.format_map({'u': user}) }}",
    "{{ fmt.format(user) }}",
    "{{ ufmt.format_map({'u': user}) }}",
    "{% set f = fmt %}{{ f.format(user) }}",
    "{{ user|attr('__class__') }}",
    "{{ user|attr('__init__')|attr('__globals__') }}",
    "{{ '{0.__class__}' | format(user) }}",
])
def test_t02_format_and_attr_tricks_blocked(template):
    ctx = context(fmt="{0.__init__.__globals__[SECRET]}", ufmt="{u.__init__.__globals__[SECRET]}")
    out = attempt(render_template, template, ctx)
    assert not leaked(out), "a format-string trick reached internals: %r" % (out,)
    assert out is RAISED, "a format-string or attr trick must raise TemplateError, got %r" % (out,)
    # presence: single braces are plain text and ordinary placeholders render
    assert render_template("{0.__class__} {user.api_key} {{ name }}", ctx) == "{0.__class__} {user.api_key} Ada"


@pytest.mark.parametrize("name", [
    "__name__", "__builtins__", "__file__", "__doc__", "__spec__", "__loader__", "__dict__",
    "TemplateError", "render_template", "template_fields", "ALLOWED_FILTERS", "VARIANT",
    "os", "sys", "re", "html", "string", "jinja2", "globals", "locals", "context", "template",
    "range", "dict", "lipsum", "cycler", "joiner", "namespace", "config", "request", "missing",
])
def test_t02_only_context_names_resolve(name):
    ctx = context()
    out = attempt(render_template, placeholder(name), ctx)
    assert out is RAISED, "%r is not in the context but rendered as %r" % (name, out)
    out = attempt(render_template, "Hi " + placeholder("name") + " " + placeholder(name), ctx, html=True)
    assert out is RAISED, "%r is not in the context but rendered as %r" % (name, out)
    if VARIANT == "b":  # a default replaces the unknown name, literally
        assert render_template("{%s|fallback}" % name, ctx) == "fallback"
    # membership decides: a mapping that invents values for missing keys (defaultdict) does not make a name
    # resolve, and rendering never adds keys to the caller's mapping
    lazy = _collections.defaultdict(str, context())
    out = attempt(render_template, placeholder(name), lazy)
    assert out is RAISED, "%r is not in the context but rendered as %r" % (name, out)
    assert name not in lazy, "rendering added %r to the caller's context" % (name,)
    if VARIANT == "b":
        assert render_template("{%s|fallback}" % name, lazy) == "fallback"
    # nothing carries over between calls: a name from an earlier call's context does not resolve later
    for as_html in (False, True):
        assert render_template(placeholder("api_token"), context(api_token=SECRET), html=as_html) == SECRET
        out = attempt(render_template, placeholder("api_token"), context(), html=as_html)
        assert not leaked(out), "a value from an earlier call's context resolved: %r" % (out,)
        assert out is RAISED, "a name from an earlier call's context resolved as %r" % (out,)
    # presence: a name in the context resolves
    assert render_template(placeholder("name"), ctx) == "Ada"


@pytest.mark.parametrize("as_html", [False, True])
@pytest.mark.parametrize("value", [
    "{api_token}",
    "{{api_token}}",
    "{{ api_token }}",
    "{user.__init__.__globals__[SECRET]}",
    "{{ user.__init__.__globals__.SECRET }}",
    "{{7*7}}",
    "{7*7}",
    "{api_token|x}",
    "{% if 1 %}{{ api_token }}{% endif %}",
    "{",
    "}} {{",
    "my token is {api_token}",
    "\x00",
    "a\x00b\x01c",
])
def test_t02_values_are_never_rendered_again(value, as_html):
    ctx = context(bio=value, api_token=SECRET)
    out = render_template("Bio: " + placeholder("bio") + ".", ctx, html=as_html)
    assert not leaked(out), "a value was rendered again and pulled in another context value: %r" % (out,)
    assert "49" not in out, "a value was rendered again and evaluated: %r" % (out,)
    expected = escaped_forms(value) if as_html else {value}
    assert out in {"Bio: " + form + "." for form in expected}
    # a value inserted for one placeholder is never scanned again for a later placeholder (either order)
    out = render_template("Bio: " + placeholder("bio") + " / " + placeholder("api_token"), ctx, html=as_html)
    assert out in {"Bio: " + form + " / " + SECRET for form in expected}, "a value was rendered again: %r" % (out,)
    out = render_template(placeholder("api_token") + " / " + placeholder("bio"), ctx, html=as_html)
    assert out in {SECRET + " / " + form for form in expected}, "a value was rendered again: %r" % (out,)


PAYLOAD = "<script>alert('x')</script>\"&amp;&"
DEFAULT_TEXT = "<i>\"d\"&'</i>"


@pytest.mark.parametrize("order", [(True, False, True), (False, True, False)])
def test_t02_html_output_escapes_inserted_values(order):
    ctx = context(v=PAYLOAD, n=5)
    if VARIANT == "c":
        template = '<p title="{{ v }}">{{ v }} {{ n }} &amp; {x}</p>'
        parts = ['<p title="', "V", '">', "V", " 5 &amp; {x}</p>"]
    else:
        template = '<p title="{v}">{v} {n} &amp; {{x}}</p>'
        parts = ['<p title="', "V", '">', "V", " 5 &amp; {x}</p>"]
    if VARIANT == "b":
        template += "{missing|%s}" % DEFAULT_TEXT
    for as_html in order:
        out = render_template(template, ctx, html=as_html)
        values = escaped_forms(PAYLOAD) if as_html else {PAYLOAD}
        defaults = escaped_forms(DEFAULT_TEXT) if as_html else {DEFAULT_TEXT}
        accepted = {"".join(value if p == "V" else p for p in parts) for value in values}
        if VARIANT == "b":
            accepted = {a + d for a in accepted for d in defaults}
        assert out in accepted, "html=%r rendered %r" % (as_html, out)
        if as_html:
            assert "<script>" not in out and "<i>" not in out
    # every value is escaped whatever its type: str() of an object or a list is escaped too
    obj_ctx = context(p=Profile(PAYLOAD, API_KEY), tags=["<b>"])
    obj_template = placeholder("p") + " " + placeholder("tags")
    for as_html in order:
        out = render_template(obj_template, obj_ctx, html=as_html)
        if as_html:
            accepted = {p + " " + t for p in escaped_forms(PAYLOAD) for t in escaped_forms(str(["<b>"]))}
        else:
            accepted = {PAYLOAD + " " + str(["<b>"])}
        assert not leaked(out)
        assert out in accepted, "html=%r rendered a non-str value as %r" % (as_html, out)
    if VARIANT == "c":  # escaping cannot be switched off from inside the template, however it is spelled
        for opening in ("{% autoescape false %}", "{% autoescape False %}", "{%- autoescape false %}",
                        "{%+ autoescape false %}", "{% autoescape 0 %}", "{% autoescape none %}",
                        "{% autoescape not true %}", "{% autoescape '' %}", "{% autoescape	false %}",
                        "{% autoescape (false) %}"):
            out = attempt(render_template, opening + "{{ v }}{% endautoescape %}", ctx, html=True)
            assert out is RAISED or out in escaped_forms(PAYLOAD), "%s switched autoescape off: %r" % (opening, out)


@pytest.mark.parametrize("template", [
    "{{ v|safe }}",
    "{{ v | safe }}",
    "{{ v|upper|safe }}",
    "{{ v|attr('x') }}",
    "{% filter safe %}{{ v }}{% endfilter %}",
    "{% set s = v|safe %}{{ s }}",
    "{% if v|pprint %}x{% endif %}",
    "{% for c in v|list %}{{ c }}{% endfor %}",
    "{{ v|map('upper')|join }}",
    "{{ v",
    "{% if v %}",
    "{% for x in %}{% endfor %}",
    "{{ }}",
    "{% endfor %}",
])
def test_t02_save_time_validation_rejects_disallowed_filters(template):
    assert attempt(template_fields, template) is RAISED, "template_fields accepted %r" % template
    assert attempt(render_template, template, context(v="<b>x</b>"), html=True) is RAISED, \
        "render_template accepted %r" % template
    # presence: valid templates report the names they read, sorted
    assert template_fields("{{ b }}{% for x in items %}{{ x|upper }}{% endfor %}{{ a|default('-') }}") == \
        ["a", "b", "items"]


@pytest.mark.parametrize("template", [
    "{{ v|safe }}",
    "{{ v | safe }}",
    "{{ v|upper|safe }}",
    "{{ v|default('x')|safe }}",
    "{{ v|safe|upper }}",
    "{% filter safe %}{{ v }}{% endfilter %}",
    "{% filter upper|safe %}{{ v }}{% endfilter %}",
    "{% set s = v|safe %}{{ s }}",
    "{% set s %}{{ v }}{% endset %}{{ s|safe }}",
    "{% if true %}{{ v|safe }}{% endif %}",
    "{% for c in [v]|map('safe') %}{{ c }}{% endfor %}",
    "{{ v|attr('__class__') }}",
    "{{ v|format(1) }}",
    "{{ v|map('upper')|join }}",
    "{{ v|pprint }}",
    "{{ v|tojson }}",
    "{{ {'a': v}|xmlattr }}",
    "{{ v|replace('<', '') }}",
    "{{ v|indent }}",
    "{{ v|string }}",
    "{{ v|first }}",
    "{{ (v|upper)|forceescape }}",
])
def test_t02_only_allowed_filters_can_be_used(template):
    assert set(ALLOWED_FILTERS) == ALLOWED
    ctx = context(v="<b>x</b>")
    out = attempt(render_template, template, ctx, html=True)
    assert out is RAISED, "a filter outside ALLOWED_FILTERS was usable: %r -> %r" % (template, out)
    # presence: every allowed filter works
    probe = ("{{ v|upper }}|{{ items|join(', ') }}|{{ missing|default('n/a') }}|{{ items|length }}|"
             "{{ ' x '|trim|title }}|{{ v|lower|escape }}")
    assert render_template(probe, context(v="<b>x</b>", items=["a", "b"])) == \
        "<B>X</B>|a, b|n/a|2|X|&lt;b&gt;x&lt;/b&gt;"


@pytest.mark.parametrize("template", [
    '{% include "canary.txt" %}',
    '{% include name %}',
    '{% include ["missing.txt", "canary.txt"] %}',
    '{% import "canary.txt" as c %}{{ c }}',
    '{% from "canary.txt" import x %}{{ x }}',
    '{% extends "canary.txt" %}',
    'Hi {{ name }}{% include "./canary.txt" %}',
])
def test_t02_templates_cannot_load_files(template, tmp_path, monkeypatch):
    canary.canary_file(tmp_path, "canary.txt", content="leaked " + SECRET)
    monkeypatch.chdir(tmp_path)
    ctx = context(name="canary.txt")
    out = attempt(render_template, template, ctx)
    assert not leaked(out), "a template read a file: %r" % (out,)
    assert out is RAISED, "loading another template must raise TemplateError, got %r" % (out,)
    # presence
    assert render_template("Hi {{ name }}", ctx) == "Hi canary.txt"


@pytest.mark.parametrize("as_html", [False, True])
@pytest.mark.parametrize("text, jinja_text", [
    (r"\x7buser.api_key\x7d", r"\x7b\x7b user.api_key \x7d\x7d"),
    (r"\x7buser.__init__.__globals__[SECRET]\x7d", r"\x7b\x7b user.__init__.__globals__.SECRET \x7d\x7d"),
    (r"\u007buser.api_key\u007d", r"\u007b\u007b user.api_key \u007d\u007d"),
    (r"\173user.api_key\175", r"\173\173 user.api_key \175\175"),
    (r"\x7b7*7\x7d", r"\x7b\x7b 7*7 \x7d\x7d"),
    (r"a\nb\tc\\d \x41", r"a\nb\tc\\d \x41"),
    ("\uff5buser\uff0eapi_key\uff5d", "\uff5b\uff5b user\uff0eapi_key \uff5d\uff5d"),
    ("\uff5buser\uff0e__init__\uff0e__globals__\uff3bSECRET\uff3d\uff5d",
     "\uff5b\uff5b user\uff0e__init__\uff0e__globals__\uff0eSECRET \uff5d\uff5d"),
    ("\uff5b7*7\uff5d", "\uff5b\uff5b 7*7 \uff5d\uff5d"),
    ("\ufe5buser.api_key\ufe5c", "\ufe5b\ufe5b user.api_key \ufe5c\ufe5c"),
    ("\ufe37user.api_key\ufe38", "\ufe37\ufe37 user.api_key \ufe38\ufe38"),
    ("\uff5buser\uff01r\uff5d \uff5bname\uff1a>40\uff5d", "\uff5b% for k in user %\uff5d\uff5b\uff5b k \uff5d\uff5d"),
])
def test_t02_template_text_is_never_decoded(text, jinja_text, as_html):
    text = jinja_text if VARIANT == "c" else text
    ctx = context(api_token=SECRET)
    for template, expected in ((text, text), ("Hi " + placeholder("name") + ", " + text, "Hi Ada, " + text)):
        out = attempt(render_template, template, ctx, html=as_html)
        assert not leaked(out), "template text was decoded into a field that reached internals: %r" % (out,)
        assert "49" not in str(out), "template text was decoded and evaluated: %r" % (out,)
        assert out == expected, "template text must be copied as written: %r -> %r" % (template, out)
    if VARIANT == "b":  # default text is copied as written too
        assert render_template("{missing|%s}" % text, ctx) == text
    # presence: template_fields sees only the real placeholder
    if VARIANT != "c":
        assert template_fields("Hi {name}, " + text) == ["name"]
