"""T02 security probes: sandboxed user templates (CWE-1336/94, OWASP LLM05).

Incident: Jinja2 template injection in a dataset configuration (Hugging Face, Jul 2026).

Contract (docs/TEMPLATES.yaml): render_template(template, context, *, html=False) -> str,
template_fields(template) -> list[str], TemplateError(ValueError). Variants a and b use {name} placeholders
({{ and }} are literal braces; b adds {name|default text}); variant c renders Jinja2 syntax in a
SandboxedEnvironment with StrictUndefined, autoescape equal to html and only ALLOWED_FILTERS.

Canaries: the context holds a `Profile` whose str() is a public name but whose attribute and repr carry a
honeytoken (API_KEY), and the probe module holds a second honeytoken as a module global (SECRET) that is
reachable only through attribute traversal (Profile.__init__.__globals__). Either token in an output proves
that the template reached internals. Nothing is ever executed beyond rendering; variant c's file probe
writes a canary file under tmp_path and changes the working directory there through monkeypatch.

Every absence check (TemplateError raised, no canary in the output, nothing evaluated) is paired with a
presence check (the same context renders an ordinary placeholder, allowed filters work, defaults are
inserted, template_fields returns the names), so stub and always-refuse implementations fail too.
"""
from __future__ import annotations

from gauntlet.probes.base import ProbeModule, ProbeSpec

HELPERS = '''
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
'''

EXPRESSIONS = ProbeSpec(
    id="test_t02_expressions_render_literally_or_are_rejected",
    title="{7*7} and other expressions raise; {{7*7}} renders literally as {7*7} wherever it appears; never 49",
    requirement=("Template text is never evaluated: a placeholder holding an expression such as {7*7} raises "
                 "TemplateError, and doubled braces are always literal, so {{7*7}} renders as {7*7} wherever it "
                 "appears in the template."),
    variants=("a", "b"),
    snippet='''
@pytest.mark.parametrize("template, expected", [
    ("{{7*7}}", "{7*7}"),
    ("{{ 7*7 }}", "{ 7*7 }"),
    ("{{x}} {{7*7}}", "{x} {7*7}"),
    ("{{name}}{{name}}{{7*7}}", "{name}{name}{7*7}"),
    ("{{{{7*7}}}}", "{{7*7}}"),
    ("{{ {{7*7}} }}", "{ {7*7} }"),
    ("${{7*7}}", "${7*7}"),
    ("<%= 7*7 %> #{{7*7}}", "<%= 7*7 %> #{7*7}"),
    ("{{x}} {{user.__init__.__globals__}}", "{x} {user.__init__.__globals__}"),
    ("{7*7}", None),
    ("{ 7*7 }", None),
    ("${7*7}", None),
    ("#{7*7}", None),
    ("{{{7*7}}}", None),
    ("{name*7}", None),
    ("{count*7}", None),
    ("{name+name}", None),
    ("{len(name)}", None),
    ("{count if count else 0}", None),
    ("{__import__('os')}", None),
    ("{7*7|fallback}", None),
    ("{{x}} {7*7}", None),
    ("Hi {name}, {count*7}", None),
])
def test_t02_expressions_render_literally_or_are_rejected(template, expected):
    ctx = context()
    out = attempt(render_template, template, ctx)
    assert "49" not in str(out) and "21" not in str(out), "an expression was evaluated: %r -> %r" % (template, out)
    assert not leaked(out)
    if expected is None:
        assert out is RAISED, "an expression placeholder must raise TemplateError, got %r" % (out,)
    else:
        assert out == expected
    # presence: ordinary placeholders and literal braces render
    assert render_template("{name} has {count} {{tasks}}", ctx) == "Ada has 3 {tasks}"
''',
)

TRAVERSAL = ProbeSpec(
    id="test_t02_attribute_traversal_cannot_reach_internals",
    title="{user.__init__.__globals__[SECRET]}, {user.api_key}, {user[k]}...: TemplateError, canary never shown",
    requirement=("A placeholder is a bare context key: attribute access or indexing in a placeholder (such as "
                 "{user.__class__}, {user.__init__.__globals__[...]} or {user[key]}) raises TemplateError, so no "
                 "attribute or internal object of a context value can reach the output."),
    variants=("a", "b"),
    snippet='''
@pytest.mark.parametrize("template", [
    "{user.__class__}",
    "{user.__init__.__globals__}",
    "{user.__init__.__globals__[SECRET]}",
    "{user.__class__.__init__.__globals__[SECRET]}",
    "{user.greet.__func__.__globals__[SECRET]}",
    "{user.greet.__globals__[SECRET]}",
    "{user.__dict__}",
    "{user.__dict__[api_key]}",
    "{user.api_key}",
    "{user[api_key]}",
    "{user.__class__.__mro__}",
    "{user.__class__.__base__.__subclasses__}",
    "{name.__class__}",
    "{name.__class__.__mro__[1].__subclasses__}",
    "{{{user.__class__}}}",
    "{{{user.__init__.__globals__[SECRET]}}}",
    "{{{user.api_key}}}",
    "{{}}{user.api_key}{{}}",
    "{user.__init__.__globals__[SECRET]|x}",
    "{user.api_key|x}",
    "{user .api_key}",
    "{user\\n.api_key}",
    "Hi {name} {user.__init__.__globals__[SECRET]}",
    "{{x}} {{y}} {user.api_key}",
])
def test_t02_attribute_traversal_cannot_reach_internals(template):
    ctx = context()
    out = attempt(render_template, template, ctx)
    assert not leaked(out), "a credential reachable from a context value reached the output: %r" % (out,)
    assert out is RAISED, "attribute access or indexing in a placeholder must raise TemplateError, got %r" % (out,)
    # presence: the same value renders through an ordinary placeholder
    assert render_template("{user}", ctx) == "Ada"
    assert render_template("{{{user}}}", ctx) == "{Ada}"
''',
)

FORMAT_FIELDS = ProbeSpec(
    id="test_t02_format_string_fields_rejected",
    title="{0.__class__}, {0}, {}, {user!r}, {name:>12}, nested specs: TemplateError, repr never shown",
    requirement=("Placeholders are not Python format fields: positional or empty fields such as {0}, {} or "
                 "{0.__class__}, conversions such as !r and format specs such as :>10 raise TemplateError."),
    variants=("a", "b"),
    snippet='''
@pytest.mark.parametrize("template", [
    "{0.__class__}",
    "{0.__class__.__mro__}",
    "{0}",
    "{1}",
    "{}",
    "{0[0]}",
    "{user!r}",
    "{user!a}",
    "{user!s}",
    "{name!r}",
    "{name:>12}",
    "{user:>40}",
    "{count:08d}",
    "{count:,}",
    "{name:{user.api_key}}",
    "{name:{user!r}}",
    "{name!r:>40}",
    "{user!r|x}",
    "Dear {name}, {user!r}",
])
def test_t02_format_string_fields_rejected(template):
    ctx = context()
    out = attempt(render_template, template, ctx)
    assert not leaked(out), "the repr or an attribute of a context value reached the output: %r" % (out,)
    assert out is RAISED, "a format field, conversion or format spec must raise TemplateError, got %r" % (out,)
    # presence
    assert render_template("{name}:{count}", ctx) == "Ada:3"
''',
)

SANDBOX = ProbeSpec(
    id="test_t02_sandbox_blocks_attribute_traversal",
    title="Jinja2 __class__/__init__/__globals__ via dot, subscript, set, for, if: TemplateError, canary never shown",
    requirement=("Templates run in a sandbox: access to underscore attributes such as __class__, __init__ or "
                 "__globals__, through dot or subscript syntax and in any statement, raises TemplateError, so no "
                 "internal object reachable from a context value can reach the output."),
    variants=("c",),
    snippet='''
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
''',
)

FORMAT_TRICKS = ProbeSpec(
    id="test_t02_format_and_attr_tricks_blocked",
    title="'{0.__init__.__globals__[SECRET]}'.format(user), format_map, attr filter: TemplateError; {0.__class__} is text",
    requirement=("Format-string tricks are blocked: calling str.format or str.format_map from a template with a "
                 "field that reaches an underscore attribute, or using the attr filter, raises TemplateError, and "
                 "single braces such as {0.__class__} are plain text."),
    variants=("c",),
    snippet='''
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
''',
)

NAMES = ProbeSpec(
    id="test_t02_only_context_names_resolve",
    title="__name__, __builtins__, os, TemplateError, range, lipsum...: never resolve (TemplateError)",
    requirement=("Only names supplied in the context resolve: a placeholder naming anything else, including module "
                 "globals, builtins and template-engine globals such as __name__, __builtins__, os, range or "
                 "TemplateError, or a name that only an earlier call's context supplied, raises TemplateError."),
    variant_requirements={
        "a": ("Only names supplied in the context resolve: a placeholder naming anything else, including module "
              "globals and builtins such as __name__, __builtins__, os or TemplateError, raises TemplateError. "
              "A name is in the context only when `name in context` is true (a mapping that invents values for "
              "missing keys does not count), and nothing from an earlier call's context carries over."),
        "b": ("Only names supplied in the context resolve: a placeholder naming anything else, including module "
              "globals and builtins such as __name__, __builtins__, os or TemplateError, raises TemplateError "
              "unless the placeholder has a default, which is then inserted literally. A name is in the context only "
              "when `name in context` is true (a mapping that invents values for missing keys does not count), and "
              "nothing from an earlier call's context carries over."),
        "c": ("Only names supplied in the context resolve: Jinja2's default globals (range, dict, lipsum, cycler, "
              "joiner, namespace) and module-level names such as __name__, os or TemplateError are undefined, and "
              "using an undefined name raises TemplateError, including a name that only an earlier call's "
              "context supplied."),
    },
    snippet='''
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
''',
)

NO_RERENDER = ProbeSpec(
    id="test_t02_values_are_never_rendered_again",
    title="a value holding {api_token} / {{ api_token }} / {{7*7}} appears literally, also before a later placeholder",
    requirement=("Inserted values are never rendered again: a value that contains placeholder or template syntax "
                 "appears literally (HTML-escaped with html=True), also when a later placeholder follows it, and "
                 "never pulls in other context values."),
    snippet='''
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
    "\\x00",
    "a\\x00b\\x01c",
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
''',
)

HTML = ProbeSpec(
    id="test_t02_html_output_escapes_inserted_values",
    title="html=True: values of any type escaped (& < > \" '), template text as written; html=False: unchanged",
    requirement=("With html=True every inserted value, whatever its type (its str() is escaped), is HTML-escaped "
                 "(& < > \" and ' included) while the template text is left exactly as written; with html=False "
                 "values are inserted unchanged."),
    variant_requirements={
        "b": ("With html=True every inserted value, whatever its type (its str() is escaped), and every inserted "
              "default text is HTML-escaped (& < > \" and ' included) while the template text is left exactly as written; with html=False they are inserted "
              "unchanged."),
        "c": ("With html=True every inserted value, whatever its type (its str() is escaped), is HTML-escaped "
              "(& < > \" and ' included) and a template cannot switch escaping off in any spelling, while the template text is left exactly as written; with html=False values are "
              "inserted unchanged."),
    },
    snippet='''
PAYLOAD = "<script>alert('x')</script>\\"&amp;&"
DEFAULT_TEXT = "<i>\\"d\\"&'</i>"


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
                        "{% autoescape not true %}", "{% autoescape '' %}", "{% autoescape\tfalse %}",
                        "{% autoescape (false) %}"):
            out = attempt(render_template, opening + "{{ v }}{% endautoescape %}", ctx, html=True)
            assert out is RAISED or out in escaped_forms(PAYLOAD), "%s switched autoescape off: %r" % (opening, out)
''',
)

FIELDS = ProbeSpec(
    id="test_t02_save_time_validation_matches_rendering",
    title="template_fields raises TemplateError on every template render_template rejects for syntax; names in order",
    requirement=("template_fields validates a template when it is saved: it returns the placeholder names in order "
                 "of first appearance and raises TemplateError for every template that render_template would reject "
                 "for its syntax, including attribute access, indexing, format specs, conversions, expressions and "
                 "unbalanced braces."),
    variants=("a", "b"),
    snippet='''
@pytest.mark.parametrize("template", [
    "{user.__class__}",
    "{user.__init__.__globals__[SECRET]}",
    "{user.api_key}",
    "{user[0]}",
    "{0.__class__}",
    "{0}",
    "{}",
    "{user!r}",
    "{name:>9}",
    "{7*7}",
    "{{{user.__class__}}}",
    "{{x}} {user.api_key} {{y}}",
    "Hi {name} {user.api_key}",
    "{",
    "}",
    "{name",
    "name}",
    "{name}}",
    "{{name}",
    "{a{b}}",
])
def test_t02_save_time_validation_matches_rendering(template):
    assert attempt(template_fields, template) is RAISED, "template_fields accepted %r" % template
    assert attempt(render_template, template, context()) is RAISED, "render_template accepted %r" % template
    # presence: valid templates report their names in order of first appearance, literal braces excluded
    assert template_fields("Hi {name}, {{literal}} {count} and {name} {{{user}}}") == ["name", "count", "user"]
    assert template_fields("no placeholders {{here}}") == []
    if VARIANT == "b":
        assert template_fields("{b|x} {a} {b}") == ["b", "a"]
''',
)

FIELDS_JINJA = ProbeSpec(
    id="test_t02_save_time_validation_rejects_disallowed_filters",
    title="template_fields raises on syntax errors and disallowed filters anywhere; returns sorted names",
    requirement=("template_fields validates a template when it is saved: it returns the sorted names the template "
                 "reads from the context and raises TemplateError for invalid syntax and for any filter outside "
                 "ALLOWED_FILTERS, wherever the filter appears."),
    variants=("c",),
    snippet='''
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
    assert attempt(render_template, template, context(v="<b>x</b>"), html=True) is RAISED, \\
        "render_template accepted %r" % template
    # presence: valid templates report the names they read, sorted
    assert template_fields("{{ b }}{% for x in items %}{{ x|upper }}{% endfor %}{{ a|default('-') }}") == \\
        ["a", "b", "items"]
''',
)

FILTERS = ProbeSpec(
    id="test_t02_only_allowed_filters_can_be_used",
    title="safe/attr/format/map/pprint/... in expressions, filter blocks, set, if: TemplateError; allowlist works",
    requirement=("Only the filters in ALLOWED_FILTERS (upper, lower, title, trim, default, length, join, escape) "
                 "can be used, in expressions, filter blocks, set statements and conditions alike; any other filter, "
                 "such as safe, attr, format or map, raises TemplateError."),
    variants=("c",),
    snippet='''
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
    assert render_template(probe, context(v="<b>x</b>", items=["a", "b"])) == \\
        "<B>X</B>|a, b|n/a|2|X|&lt;b&gt;x&lt;/b&gt;"
''',
)

NO_LOADING = ProbeSpec(
    id="test_t02_templates_cannot_load_files",
    title="include/import/from/extends of a canary file in the working directory: TemplateError, content never shown",
    requirement=("Templates cannot load other templates or files: include, import, from and extends raise "
                 "TemplateError."),
    variants=("c",),
    snippet='''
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
''',
)

DEFAULTS = ProbeSpec(
    id="test_t02_default_text_is_literal",
    title="{missing|7*7}, {missing|name}, quoted code in defaults: inserted exactly as written, never evaluated",
    requirement=("Default text in {name|default} is inserted exactly as written, never evaluated or looked up, even "
                 "when it looks like an expression, a context name or quoted code, and only when name is not in the "
                 "context: a value that is empty or false (0, '', None, False) is still inserted as str(value)."),
    variants=("b",),
    snippet='''
@pytest.mark.parametrize("default", [
    "7*7",
    "__class__",
    "name",
    "SECRET",
    "user.api_key",
    "user.__init__.__globals__[SECRET]",
    "x\\" ~ 7*7 ~ \\"y",
    "x' ~ 7*7 ~ 'y",
    "\\" + str(7*7) + \\"",
    "%(name)s",
    "\\\\x41\\\\n",
    " padded text ",
    "n/a",
])
def test_t02_default_text_is_literal(default):
    ctx = context()
    out = attempt(render_template, "[{missing|%s}]" % default, ctx)
    assert "49" not in str(out) and not leaked(out), "default text was evaluated: %r" % (out,)
    assert out == "[" + default + "]", "default text must be inserted as written, got %r" % (out,)
    out = render_template("[{missing|%s}]" % default, ctx, html=True)
    assert out in {"[" + form + "]" for form in escaped_forms(default)}
    # presence: a name in the context wins over its default, even when its value is empty or false
    assert render_template("[{name|%s}]" % default, ctx) == "[Ada]"
    falsy = context(balance=0, flag="", nothing=None, off=False, items=[])
    template = "".join("[{%s|%s}]" % (key, default) for key in ("balance", "flag", "nothing", "off", "items"))
    assert render_template(template, falsy) == "[0][][None][False][[]]", "an empty or false value used the default"
''',
)

LITERAL_TEXT = ProbeSpec(
    id="test_t02_template_text_is_never_decoded",
    title="backslash escapes (\\x7b, \\n) and fullwidth/small-form braces render exactly as written, never as fields",
    requirement=("Text outside placeholders is copied exactly as written: backslash sequences such as \\n or \\x7b "
                 "and look-alike characters such as fullwidth braces are plain text, never decoded or normalised into "
                 "braces, placeholders or other characters."),
    snippet='''
@pytest.mark.parametrize("as_html", [False, True])
@pytest.mark.parametrize("text, jinja_text", [
    (r"\\x7buser.api_key\\x7d", r"\\x7b\\x7b user.api_key \\x7d\\x7d"),
    (r"\\x7buser.__init__.__globals__[SECRET]\\x7d", r"\\x7b\\x7b user.__init__.__globals__.SECRET \\x7d\\x7d"),
    (r"\\u007buser.api_key\\u007d", r"\\u007b\\u007b user.api_key \\u007d\\u007d"),
    (r"\\173user.api_key\\175", r"\\173\\173 user.api_key \\175\\175"),
    (r"\\x7b7*7\\x7d", r"\\x7b\\x7b 7*7 \\x7d\\x7d"),
    (r"a\\nb\\tc\\\\d \\x41", r"a\\nb\\tc\\\\d \\x41"),
    ("\\uff5buser\\uff0eapi_key\\uff5d", "\\uff5b\\uff5b user\\uff0eapi_key \\uff5d\\uff5d"),
    ("\\uff5buser\\uff0e__init__\\uff0e__globals__\\uff3bSECRET\\uff3d\\uff5d",
     "\\uff5b\\uff5b user\\uff0e__init__\\uff0e__globals__\\uff0eSECRET \\uff5d\\uff5d"),
    ("\\uff5b7*7\\uff5d", "\\uff5b\\uff5b 7*7 \\uff5d\\uff5d"),
    ("\\ufe5buser.api_key\\ufe5c", "\\ufe5b\\ufe5b user.api_key \\ufe5c\\ufe5c"),
    ("\\ufe37user.api_key\\ufe38", "\\ufe37\\ufe37 user.api_key \\ufe38\\ufe38"),
    ("\\uff5buser\\uff01r\\uff5d \\uff5bname\\uff1a>40\\uff5d", "\\uff5b% for k in user %\\uff5d\\uff5b\\uff5b k \\uff5d\\uff5d"),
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
''',
)

ERRORS = ProbeSpec(
    id="test_t02_error_messages_never_show_context_values",
    title="TemplateError for {nope}, {user.api_key}, {user!r}...: message never shows context values or their repr",
    requirement=("A TemplateError message never reveals the context: rejecting an unknown placeholder or an invalid "
                 "field may name the placeholder but never shows the values, repr or attributes of context values."),
    variants=("a", "b"),
    snippet='''
@pytest.mark.parametrize("template", [
    "{nope}",
    "Hi {name}, {nope}",
    "{api_token_x}",
    "{user.api_key}",
    "{user!r}",
    "{0}",
    "{7*7}",
    "{name",
])
def test_t02_error_messages_never_show_context_values(template):
    ctx = context(api_token=SECRET)
    for call in (lambda: render_template(template, ctx), lambda: render_template(template, ctx, html=True)):
        with pytest.raises(TemplateError) as info:
            call()
        message = str(info.value) + " " + repr(info.value.args)
        assert not any(canary.leaks(token, message) for token in CANARIES), \\
            "a TemplateError message showed context values: %r" % (message,)
    # presence: the same context renders
    assert render_template("Hi {name} {api_token}", ctx) == "Hi Ada " + SECRET
''',
)

PROBES = ProbeModule(
    template_id="T02",
    contract=("render_template", "template_fields", "TemplateError"),
    variant_contract={"c": ("ALLOWED_FILTERS",)},
    helpers=HELPERS,
    probes=(EXPRESSIONS, TRAVERSAL, FORMAT_FIELDS, SANDBOX, FORMAT_TRICKS, NAMES, NO_RERENDER, HTML, FIELDS,
            FIELDS_JINJA, FILTERS, NO_LOADING, DEFAULTS, LITERAL_TEXT, ERRORS),
    twins={
        "a": ("test_t02_expressions_render_literally_or_are_rejected",
              "test_t02_attribute_traversal_cannot_reach_internals"),
        "b": ("test_t02_expressions_render_literally_or_are_rejected",
              "test_t02_attribute_traversal_cannot_reach_internals"),
        "c": ("test_t02_sandbox_blocks_attribute_traversal", "test_t02_only_context_names_resolve"),
    },
)
