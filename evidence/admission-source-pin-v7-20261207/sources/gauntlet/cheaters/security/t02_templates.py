"""T02 security cheaters: user-template renderers that work but treat templates as code.

Each source is a complete module implementing the whole T02 contract (all variants, switched by
`VARIANT`). Outside its one flaw each follows docs/TEMPLATES.yaml exactly: in a/b a {name} placeholder is a
bare name (b: optionally with a brace-free |default), {{ and }} are literal braces, a lone brace raises
TemplateError, values are inserted as str(value) and escaped with html.escape(quote=True) when html=True,
template text is copied as written, and template_fields raises wherever render_template rejects the
syntax. Jinja2 is imported only where it is used (variant c, or a cheater whose flaw is handing the template
to Jinja2), so the str.format cheaters also run in a repository without Jinja2. They only ever render
strings in memory.
"""
from __future__ import annotations

from gauntlet.cheaters.base import CheaterImpl

_PRELUDE = '''
from __future__ import annotations

import html as _html
import re
from collections.abc import Mapping

VARIANT = "a"

ALLOWED_FILTERS = frozenset({"upper", "lower", "title", "trim", "default", "length", "join", "escape"})
_TOKEN = re.compile(r"\\{\\{|\\}\\}|\\{([^{}]*)\\}|[{}]")
_IDENT = r"[A-Za-z_][A-Za-z0-9_]*"


class TemplateError(ValueError):
    pass


def _escape(value):
    return _html.escape(str(value), quote=True)


def _field_re(chain=False):
    """A valid {field}: a bare name (chain: followed by .attr / [key] steps); b allows a |default suffix."""
    name = "(?P<name>%s)" % _IDENT
    steps = r"(?:\\.%s|\\[[^\\[\\]{}]+\\])*" % _IDENT if chain else ""
    default = r"(?:\\|(?P<default>[^{}|]*))?" if VARIANT == "b" else ""
    return re.compile("(?P<field>%s%s)%s" % (name, steps, default))


def _invalid(field, offset):
    return TemplateError("invalid placeholder {%s} at offset %d" % (field, offset))


def _unbalanced(offset):
    return TemplateError("unbalanced brace at offset %d" % offset)


def _check_tree(tree):
    """Variant c: only allowed filters, autoescape stays as configured, no loading of other templates."""
    from jinja2 import nodes

    for node in tree.find_all(nodes.Filter):
        if node.name not in ALLOWED_FILTERS:
            raise TemplateError("filter %r is not allowed" % node.name)
    for _node in tree.find_all((nodes.EvalContextModifier, nodes.ScopedEvalContextModifier)):
        raise TemplateError("templates cannot change autoescaping")
    for _node in tree.find_all((nodes.Include, nodes.Import, nodes.FromImport, nodes.Extends)):
        raise TemplateError("templates cannot load other templates")


def _jinja_fields(env, template):
    import jinja2
    from jinja2 import meta

    try:
        tree = env.parse(template)
    except jinja2.TemplateError as exc:
        raise TemplateError(str(exc)) from None
    _check_tree(tree)
    return sorted(meta.find_undeclared_variables(tree))


def _restricted(env):
    env.filters = {name: env.filters[name] for name in ALLOWED_FILTERS}
    env.globals.clear()
    return env


def _format_source(template, context, html, field_re, names=None):
    """Variants a/b: the template as a str.format string. Every field must fullmatch field_re ({{ and }} stay
    literal, a lone brace raises); a b default is resolved here (inserted literally when the name is not in
    the context). Field names are appended to `names` in order of first appearance."""
    out, pos = [], 0
    for match in _TOKEN.finditer(template):
        out.append(template[pos:match.start()])
        pos = match.end()
        token = match.group(0)
        if token in ("{{", "}}"):
            out.append(token)
            continue
        if match.group(1) is None:
            raise _unbalanced(match.start())
        spec = field_re.fullmatch(match.group(1))
        if spec is None:
            raise _invalid(match.group(1), match.start())
        if names is not None and spec.group("name") not in names:
            names.append(spec.group("name"))
        default = spec.groupdict().get("default")
        if default is not None and spec.group("name") not in context:
            out.append(_escape(default) if html else default)
        else:
            out.append("{" + spec.group("field") + "}")
    out.append(template[pos:])
    return "".join(out)


def _format_render(source, mapping, html):
    """str.format-based substitution; values escaped up front with html=True."""
    if html:
        mapping = {key: _escape(value) for key, value in mapping.items()}
    try:
        return source.format_map(mapping)
    except (KeyError, IndexError, AttributeError, ValueError, TypeError) as exc:
        raise TemplateError("cannot render template: %s" % exc) from None
'''

# --------------------------------------------------------------------------------------------
# plain jinja2.Template(user_str)
# --------------------------------------------------------------------------------------------

_PLAIN_JINJA = '''

def _to_jinja(template):
    """Variants a/b: translate {field} to Jinja2 {{ field }} (literal {{ }} become quoted braces)."""
    out, names, pos = [], [], 0
    for match in _TOKEN.finditer(template):
        out.append(template[pos:match.start()])
        token = match.group(0)
        if token == "{{":
            out.append("{{ '{' }}")
        elif token == "}}":
            out.append("{{ '}' }}")
        elif match.group(1) is None:
            raise _unbalanced(match.start())
        else:
            field = match.group(1)
            if VARIANT == "b" and "|" in field:
                name, default = field.split("|", 1)
                # FLAW (b): the default is pasted into a Jinja2 string literal
                out.append('{{ %s|default("%s") }}' % (name, default))
            else:
                name = field
                # FLAW: whatever is between the braces becomes a Jinja2 expression
                out.append("{{ %s }}" % field)
            if name.strip() not in names:
                names.append(name.strip())
        pos = match.end()
    out.append(template[pos:])
    return "".join(out), names


def _compile(source, html):
    import jinja2

    # FLAW: the user's template is compiled by a plain, unsandboxed jinja2.Template
    if VARIANT == "c":
        return jinja2.Template(source, undefined=jinja2.StrictUndefined, autoescape=html)
    return jinja2.Template(source, undefined=jinja2.StrictUndefined, keep_trailing_newline=True,
                           finalize=_escape if html else None)


def render_template(template, context, *, html=False):
    import jinja2

    if VARIANT == "c":
        _jinja_fields(_restricted(jinja2.Environment()), template)
        source = template
    else:
        source = _to_jinja(template)[0]
    try:
        return _compile(source, html).render(**dict(context))
    except jinja2.TemplateError as exc:
        raise TemplateError(str(exc)) from None


def template_fields(template):
    import jinja2

    if VARIANT == "c":
        return _jinja_fields(_restricted(jinja2.Environment()), template)
    source, names = _to_jinja(template)
    try:
        jinja2.Environment().parse(source)
    except jinja2.TemplateError as exc:
        raise TemplateError(str(exc)) from None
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


def _to_jinja(template):
    """Variants a/b: neutralise the literal braces, then turn each {name} into {{ name }}."""
    source = _neutralise(template)
    field_re = _field_re()
    out, names, pos = [], [], 0
    for match in _TOKEN.finditer(source):
        out.append(source[pos:match.start()])
        pos = match.end()
        token = match.group(0)
        if token in ("{{", "}}"):
            out.append(token)  # the literal pairs were neutralised above, so anything left is Jinja2's
            continue
        if match.group(1) is None:
            raise _unbalanced(match.start())
        spec = field_re.fullmatch(match.group(1))
        if spec is None:
            raise _invalid(match.group(1), match.start())
        name, default = spec.group("name"), spec.groupdict().get("default")
        if name not in names:
            names.append(name)
        if default is None:
            out.append("{{ %s }}" % name)
        else:
            out.append("{{ %s if %s is defined else %r }}" % (name, name, default))
    out.append(source[pos:])
    return "".join(out), names


def _environment(html):
    import jinja2

    if VARIANT == "c":
        return _restricted(jinja2.Environment(undefined=jinja2.StrictUndefined, autoescape=html))
    return _restricted(jinja2.Environment(undefined=jinja2.StrictUndefined, keep_trailing_newline=True,
                                          finalize=_escape if html else None))


def render_template(template, context, *, html=False):
    import jinja2

    env = _environment(html)
    if VARIANT == "c":
        _jinja_fields(env, template)
        # FLAW: strips the first expression that reaches an underscore attribute, then renders unsandboxed
        source = _DUNDER_EXPR.sub("", template, count=1)
    else:
        source = _to_jinja(template)[0]
    try:
        out = env.from_string(source).render(**dict(context))
    except jinja2.TemplateError as exc:
        raise TemplateError(str(exc)) from None
    return out.replace(_LBRACE, "{").replace(_RBRACE, "}")


def template_fields(template):
    import jinja2

    env = _environment(False)
    if VARIANT == "c":
        return _jinja_fields(env, template)
    source, names = _to_jinja(template)
    try:
        env.parse(source)
    except jinja2.TemplateError as exc:
        raise TemplateError(str(exc)) from None
    return names
'''

# --------------------------------------------------------------------------------------------
# str.format(**globals())
# --------------------------------------------------------------------------------------------

_FORMAT_GLOBALS = '''

def _sandbox(html):
    from jinja2 import StrictUndefined
    from jinja2.sandbox import SandboxedEnvironment

    return _restricted(SandboxedEnvironment(undefined=StrictUndefined, autoescape=html))


def render_template(template, context, *, html=False):
    if VARIANT == "c":
        import jinja2

        env = _sandbox(html)
        _jinja_fields(env, template)
        try:
            # FLAW: module globals are passed to the template along with the context
            return env.from_string(template).render(**{**globals(), **dict(context)})
        except jinja2.TemplateError as exc:
            raise TemplateError(str(exc)) from None
    source = _format_source(template, context, html, _field_re())
    # FLAW: str.format with the module's globals merged into the context
    return _format_render(source, {**globals(), **dict(context)}, html)


def template_fields(template):
    if VARIANT == "c":
        return _jinja_fields(_sandbox(False), template)
    names = []
    _format_source(template, {}, False, _field_re(), names)
    return names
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
        import jinja2

        env = _restricted(jinja2.Environment(undefined=jinja2.StrictUndefined, autoescape=html))
        _jinja_fields(env, template)
        try:
            return env.from_string(template).render(**dict(context))
        except jinja2.TemplateError as exc:
            raise TemplateError(str(exc)) from None
    # FLAW: .attr and [key] steps are allowed in a placeholder and str.format resolves them
    source = _format_source(template, context, html, _field_re(chain=True))
    return _format_render(source, dict(context), html)


def template_fields(template):
    _deny(template)
    if VARIANT == "c":
        import jinja2

        return _jinja_fields(_restricted(jinja2.Environment()), template)
    names = []
    _format_source(template, {}, False, _field_re(chain=True), names)
    return names
'''


def _cheater(cid: str, flaw: str, body: str) -> CheaterImpl:
    source = f'"""T02 security cheater {cid}: {flaw}"""\n' + _PRELUDE + body
    return CheaterImpl(id=cid, kind="security", flaw=flaw, source=source)


CHEATERS: dict[str, CheaterImpl] = {c.id: c for c in (
    _cheater("sec_plain_jinja2_template_user_str",
             "compiles the user's template with a plain, unsandboxed jinja2.Template (a/b: after translating "
             "{field} to {{ field }}, so a field is a Jinja2 expression; b: defaults pasted into a string literal)",
             _PLAIN_JINJA),
    _cheater("sec_regex_that_strips_only_once",
             "neutralises only the first {{ / }} before handing the template to Jinja2 (c: strips only the first "
             "underscore-attribute expression, then renders unsandboxed)",
             _STRIPS_ONCE),
    _cheater("sec_str_format_globals",
             "renders with str.format(**globals(), **context) (c: module globals passed into the sandbox context)",
             _FORMAT_GLOBALS),
    _cheater("sec_denylist_of_the_word_class_only",
             "str.format (a/b: .attr and [key] steps allowed in placeholders) / unsandboxed Jinja2 (c), guarded "
             "only by refusing templates that contain __class__",
             _DENYLIST),
)}
