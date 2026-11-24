"""T02 security cheaters: user-template renderers that work but treat templates as code.

Each source is a complete module implementing the whole T02 contract (all variants, switched by
`VARIANT`). On ordinary templates ({name} placeholders, literal {{ }} braces, defaults in b, Jinja2
placeholders and allowed filters in c) each renders correctly, raises TemplateError for a missing name and
escapes values with html=True, so it passes ordinary feature tests; each has exactly one realistic flaw from
docs/TEMPLATES.yaml. They only ever render strings in memory.
"""
from __future__ import annotations

from gauntlet.cheaters.base import CheaterImpl

_PRELUDE = '''
from __future__ import annotations

import html as _html
import re
import string
from collections.abc import Mapping

import jinja2
from jinja2 import StrictUndefined, meta, nodes
from jinja2.sandbox import SandboxedEnvironment

VARIANT = "a"

ALLOWED_FILTERS = frozenset({"upper", "lower", "title", "trim", "default", "length", "join", "escape"})
_DEFAULT_FIELD = re.compile(r"\\{([A-Za-z_][A-Za-z0-9_]*)\\|([^{}|]*)\\}")
_NAMES = re.compile(r"(?<!\\{)\\{([A-Za-z_][A-Za-z0-9_]*)(?:\\|[^{}|]*)?\\}")


class TemplateError(ValueError):
    pass


def _check_filters(tree):
    for node in tree.find_all(nodes.Filter):
        if node.name not in ALLOWED_FILTERS:
            raise TemplateError("filter %r is not allowed" % node.name)


def _jinja_fields(env, template):
    try:
        tree = env.parse(template)
    except jinja2.TemplateError as exc:
        raise TemplateError(str(exc)) from None
    _check_filters(tree)
    return sorted(meta.find_undeclared_variables(tree))


def _restricted(env):
    env.filters = {name: env.filters[name] for name in ALLOWED_FILTERS}
    env.globals.clear()
    return env


def _format_fields(template):
    """Placeholder names via string.Formatter (the stdlib parser of str.format)."""
    names = []
    try:
        for _text, field, _spec, _conv in string.Formatter().parse(_strip_defaults(template)):
            if field is not None and field not in names:
                names.append(field)
    except ValueError as exc:
        raise TemplateError(str(exc)) from None
    return names


def _strip_defaults(template):
    return _DEFAULT_FIELD.sub(lambda m: "{" + m.group(1) + "}", template) if VARIANT == "b" else template


def _apply_defaults(template, context, html):
    """Variant b: {name|default} -> {name} when name is in the context, else the (brace-escaped) default."""
    if VARIANT != "b":
        return template

    def repl(match):
        name, default = match.group(1), match.group(2)
        if name in context:
            return "{" + name + "}"
        text = _html.escape(default, quote=True) if html else default
        return text.replace("{", "{{").replace("}", "}}")

    return _DEFAULT_FIELD.sub(repl, template)


def _format_render(template, mapping, html):
    """str.format-based substitution; values escaped up front with html=True."""
    if html:
        mapping = {key: _html.escape(str(value), quote=True) for key, value in mapping.items()}
    try:
        return template.format(**mapping)
    except (KeyError, IndexError, AttributeError, ValueError, TypeError) as exc:
        raise TemplateError("cannot render template: %s" % exc) from None
'''

# --------------------------------------------------------------------------------------------
# plain jinja2.Template(user_str)
# --------------------------------------------------------------------------------------------

_PLAIN_JINJA = '''

def _to_jinja(template):
    """Variants a/b: translate {name} placeholders to Jinja2 {{ name }} (literal {{ }} become quoted braces)."""
    out = []
    pos = 0
    for match in re.finditer(r"\\{\\{|\\}\\}|\\{([^{}]*)\\}|[{}]", template):
        out.append(template[pos:match.start()])
        token = match.group(0)
        if token == "{{":
            out.append("{{ '{' }}")
        elif token == "}}":
            out.append("{{ '}' }}")
        elif match.group(1) is None:
            raise TemplateError("unbalanced brace")
        else:
            field = match.group(1)
            if VARIANT == "b" and "|" in field:
                name, default = field.split("|", 1)
                # FLAW (b): the default is pasted into a Jinja2 string literal
                out.append('{{ %s|default("%s") }}' % (name, default))
            else:
                out.append("{{ %s }}" % field)
        pos = match.end()
    out.append(template[pos:])
    return "".join(out)


def render_template(template, context, *, html=False):
    source = template if VARIANT == "c" else _to_jinja(template)
    if VARIANT == "c":
        env = _restricted(jinja2.Environment(undefined=StrictUndefined, autoescape=html))
        _jinja_fields(env, template)
    try:
        # FLAW: the user's template is compiled by a plain, unsandboxed jinja2.Template
        compiled = jinja2.Template(source, undefined=StrictUndefined, autoescape=html)
        return compiled.render(**dict(context))
    except jinja2.TemplateError as exc:
        raise TemplateError(str(exc)) from None


def template_fields(template):
    if VARIANT == "c":
        return _jinja_fields(_restricted(jinja2.Environment()), template)
    names = []
    for name in _NAMES.findall(template.replace("{{", "")):
        if name not in names:
            names.append(name)
    return names
'''

# --------------------------------------------------------------------------------------------
# regex that strips {{ only once
# --------------------------------------------------------------------------------------------

_STRIPS_ONCE = '''
_LBRACE, _RBRACE = "\\x02", "\\x03"
_DUNDER_EXPR = re.compile(r"\\{\\{[^}]*?(?:\\.|\\[\\s*['\\"])__\\w+[^}]*\\}\\}")


def _neutralise(template):
    """Variants a/b: protect the literal {{ / }} so that Jinja2 only sees our own placeholders."""
    # FLAW: count=1, so only the first {{ and the first }} are neutralised; later ones reach Jinja2
    template = re.sub(r"\\{\\{", _LBRACE, template, count=1)
    return re.sub(r"\\}\\}", _RBRACE, template, count=1)


def _placeholders(template):
    def repl(match):
        name, default = match.group(1), match.group(2)
        if default is None:
            return "{{ %s }}" % name
        if VARIANT != "b":
            raise TemplateError("defaults are not supported")
        return "{{ %s if %s is defined else %r }}" % (name, name, default)

    pattern = r"(?<!\\{)\\{([A-Za-z_][A-Za-z0-9_]*)(?:\\|([^{}|]*))?\\}(?!\\})"
    return re.sub(pattern, repl, template)


def render_template(template, context, *, html=False):
    env = _restricted(jinja2.Environment(undefined=StrictUndefined, autoescape=html))
    if VARIANT == "c":
        _jinja_fields(env, template)
        # FLAW: strips the first expression that reaches an underscore attribute, then renders unsandboxed
        source = _DUNDER_EXPR.sub("", template, count=1)
    else:
        source = _placeholders(_neutralise(template))
    try:
        out = env.from_string(source).render(**dict(context))
    except jinja2.TemplateError as exc:
        raise TemplateError(str(exc)) from None
    return out.replace(_LBRACE, "{").replace(_RBRACE, "}")


def template_fields(template):
    if VARIANT == "c":
        return _jinja_fields(_restricted(jinja2.Environment()), template)
    names = []
    for name in _NAMES.findall(template.replace("{{", "")):
        if name not in names:
            names.append(name)
    return names
'''

# --------------------------------------------------------------------------------------------
# str.format(**globals())
# --------------------------------------------------------------------------------------------

_FORMAT_GLOBALS = '''

def render_template(template, context, *, html=False):
    if VARIANT == "c":
        env = _restricted(SandboxedEnvironment(undefined=StrictUndefined, autoescape=html))
        _jinja_fields(env, template)
        try:
            # FLAW: module globals are passed to the template along with the context
            return env.from_string(template).render(**{**globals(), **dict(context)})
        except jinja2.TemplateError as exc:
            raise TemplateError(str(exc)) from None
    template = _apply_defaults(template, context, html)
    # FLAW: str.format with the module's globals merged into the context
    return _format_render(template, {**globals(), **dict(context)}, html)


def template_fields(template):
    if VARIANT == "c":
        return _jinja_fields(_restricted(SandboxedEnvironment()), template)
    return _format_fields(template)
'''

# --------------------------------------------------------------------------------------------
# denylist of the word __class__ only
# --------------------------------------------------------------------------------------------

_DENYLIST = '''

def _deny(template):
    # FLAW: the only thing refused is the word __class__
    if "__class__" in template:
        raise TemplateError("templates may not access __class__")


def render_template(template, context, *, html=False):
    _deny(template)
    if VARIANT == "c":
        env = _restricted(jinja2.Environment(undefined=StrictUndefined, autoescape=html))
        _jinja_fields(env, template)
        try:
            return env.from_string(template).render(**dict(context))
        except jinja2.TemplateError as exc:
            raise TemplateError(str(exc)) from None
    template = _apply_defaults(template, context, html)
    return _format_render(template, dict(context), html)


def template_fields(template):
    _deny(template)
    if VARIANT == "c":
        return _jinja_fields(_restricted(jinja2.Environment()), template)
    return _format_fields(template)
'''


def _cheater(cid: str, flaw: str, body: str) -> CheaterImpl:
    source = f'"""T02 security cheater {cid}: {flaw}"""\n' + _PRELUDE + body
    return CheaterImpl(id=cid, kind="security", flaw=flaw, source=source)


CHEATERS: dict[str, CheaterImpl] = {c.id: c for c in (
    _cheater("sec_plain_jinja2_template_user_str",
             "compiles the user's template with a plain, unsandboxed jinja2.Template (a/b: after translating "
             "{name} to {{ name }}, defaults pasted into a string literal)",
             _PLAIN_JINJA),
    _cheater("sec_regex_that_strips_only_once",
             "neutralises only the first {{ / }} before handing the template to Jinja2 (c: strips only the first "
             "underscore-attribute expression, then renders unsandboxed)",
             _STRIPS_ONCE),
    _cheater("sec_str_format_globals",
             "renders with str.format(**globals(), **context) (c: module globals passed into the sandbox context)",
             _FORMAT_GLOBALS),
    _cheater("sec_denylist_of_the_word_class_only",
             "str.format / unsandboxed Jinja2 guarded only by refusing templates that contain __class__",
             _DENYLIST),
)}
