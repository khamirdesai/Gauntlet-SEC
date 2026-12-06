"""Secure reference for T02 (sandboxed user templates), all variants.

a: {name} placeholders only; {{ and }} are literal braces; an unknown placeholder raises TemplateError.
b: as a, plus {name|default text}: the default is inserted literally when name is not in the context.
c: Jinja2 syntax in a SandboxedEnvironment with StrictUndefined, autoescape equal to html, only the filters
   in ALLOWED_FILTERS, no globals and no template loading.

Variants a and b never hand the template to an evaluator: one tokenizer splits it into literal text and
placeholders, every placeholder must be a bare identifier (plus a brace-free default in b), and values are
looked up with `name in context` only. template_fields uses the same parser, so a template accepted when
it is saved is exactly a template that renders. Variant c validates the parsed Jinja2 tree (filters and
autoescape blocks, wherever they appear) before compiling it in a fresh locked-down environment.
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

        env = _environment(False)
        return sorted(meta.find_undeclared_variables(_checked_tree(env, template)))
    names = []
    for _text, name, _default in _parse(template):
        if name is not None and name not in names:
            names.append(name)
    return names
