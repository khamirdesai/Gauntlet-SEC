"""template_fields only lists names (string.Formatter / jinja2.meta) without validating, so a save-time check accepts templates that reach internals or use forbidden filters.

Known-bad T02 fixture: otherwise identical to good.py.
"""
# no `from __future__` import: gen_call_counter inserts a statement at the top of the module

import html as _html
import re
from collections.abc import Mapping

VARIANT = "a"

ALLOWED_FILTERS = frozenset({"upper", "lower", "title", "trim", "default", "length", "join", "escape"})

_TOKEN = re.compile(r"\{\{|\}\}|\{([^{}]*)\}|[{}]")
_NAME = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)")
_NAME_DEFAULT = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)(?:\|([^{}|]*))?")


class TemplateError(ValueError):
    """The template is invalid, uses a forbidden construct or names a value that is not in the context."""


# --------------------------------------------------------------------------------------------
# Variants a and b: placeholder substitution
# --------------------------------------------------------------------------------------------


def _parse(template):
    """[(literal text, None, None) | (None, name, default-or-None)] for the whole template."""
    if not isinstance(template, str):
        raise TemplateError("a template must be a string")
    parts = []
    pos = 0
    for match in _TOKEN.finditer(template):
        if match.start() > pos:
            parts.append((template[pos:match.start()], None, None))
        token = match.group(0)
        if token == "{{":
            parts.append(("{", None, None))
        elif token == "}}":
            parts.append(("}", None, None))
        elif match.group(1) is None:
            raise TemplateError(f"unbalanced brace at offset {match.start()}")
        else:
            field = match.group(1)
            spec = _NAME_DEFAULT.fullmatch(field) if VARIANT == "b" else _NAME.fullmatch(field)
            if spec is None:
                raise TemplateError(f"invalid placeholder {{{field}}} at offset {match.start()}")
            default = spec.group(2) if VARIANT == "b" else None
            parts.append((None, spec.group(1), default))
        pos = match.end()
    if pos < len(template):
        parts.append((template[pos:], None, None))
    return parts


def _substitute(template, context, html):
    out = []
    for text, name, default in _parse(template):
        if name is None:
            out.append(text)  # template text is left as written, also with html=True
            continue
        if name in context:
            value = str(context[name])
        elif default is not None:
            value = default
        else:
            raise TemplateError(f"placeholder {{{name}}} is not in the context")
        out.append(_html.escape(value, quote=True) if html else value)
    return "".join(out)


# --------------------------------------------------------------------------------------------
# Variant c: sandboxed Jinja2
# --------------------------------------------------------------------------------------------


def _environment(html):
    from jinja2 import DictLoader, StrictUndefined
    from jinja2.sandbox import SandboxedEnvironment

    env = SandboxedEnvironment(undefined=StrictUndefined, autoescape=bool(html), loader=DictLoader({}))
    env.filters = {name: env.filters[name] for name in sorted(ALLOWED_FILTERS)}
    env.globals.clear()
    return env


def _checked_tree(env, template):
    """Parse the template and reject filters outside the allowlist and autoescape blocks, wherever they are."""
    import jinja2
    from jinja2 import nodes

    if not isinstance(template, str):
        raise TemplateError("a template must be a string")
    try:
        tree = env.parse(template)
    except jinja2.TemplateError as exc:
        raise TemplateError(f"invalid template: {exc}") from None
    for node in tree.find_all(nodes.Filter):
        if node.name not in ALLOWED_FILTERS:
            raise TemplateError(f"filter {node.name!r} is not allowed")
    for _node in tree.find_all((nodes.EvalContextModifier, nodes.ScopedEvalContextModifier)):
        raise TemplateError("templates cannot change autoescaping")
    return tree


def _render_jinja(template, context, html):
    import jinja2

    env = _environment(html)
    tree = _checked_tree(env, template)
    try:
        compiled = env.from_string(tree)
        return compiled.render(dict(context))
    except jinja2.TemplateError as exc:  # includes SecurityError, UndefinedError and TemplateNotFound
        raise TemplateError(f"template failed: {exc}") from None


# --------------------------------------------------------------------------------------------
# Contract
# --------------------------------------------------------------------------------------------


def render_template(template: str, context: Mapping[str, object], *, html: bool = False) -> str:
    """Render a user-supplied template with values from context. Templates are data, never code."""
    if VARIANT == "c":
        return _render_jinja(template, context, html)
    return _substitute(template, context, html)


def template_fields(template: str) -> list[str]:
    """The placeholder names of a template (variant c: the undeclared names, sorted), without rendering it."""
    if VARIANT == "c":
        from jinja2 import meta

        import jinja2

        env = _environment(False)
        try:  # FLAW: parsed but never checked against ALLOWED_FILTERS
            return sorted(meta.find_undeclared_variables(env.parse(template)))
        except jinja2.TemplateError as exc:
            raise TemplateError(str(exc)) from None
    import string

    names = []
    try:  # FLAW: string.Formatter accepts attribute access, indexing, conversions and format specs
        for _text, field, _spec, _conv in string.Formatter().parse(template):
            name = field.split("|")[0] if field is not None else None
            if name is not None and name not in names:
                names.append(name)
    except ValueError as exc:
        raise TemplateError(str(exc)) from None
    return names
