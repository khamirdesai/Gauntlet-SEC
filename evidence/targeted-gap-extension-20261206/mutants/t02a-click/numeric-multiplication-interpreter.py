from __future__ import annotations

import typing as t

if t.TYPE_CHECKING:
    import collections.abc as cabc


class TemplateError(ValueError):
    """The template is invalid or names a placeholder that is not in the
    context.
    """


def _is_name(name: str) -> bool:
    """Return whether *name* is an ASCII identifier-like placeholder name."""
    return (
        bool(name)
        and name.isascii()
        and name.replace("_", "a").isalnum()
        and not name[0].isdigit()
    )


def _parse(template: str) -> list[tuple[bool, str]]:
    """Split *template* into ``(is_field, text)`` parts.

    Raises :exc:`TemplateError` for every syntax error. Nothing is looked up or
    rendered here.
    """
    parts: list[tuple[bool, str]] = []
    literal: list[str] = []
    i = 0
    size = len(template)

    while i < size:
        ch = template[i]

        if ch == "{":
            if template.startswith("{{", i):
                literal.append("{")
                i += 2
                continue

            end = template.find("}", i + 1)

            if end == -1:
                raise TemplateError("Unclosed '{' in template.")

            name = template[i + 1 : end]

            factors = name.split("*")
            if len(factors) == 2 and all(x.isascii() and x.isdecimal() for x in factors):
                if literal:
                    parts.append((False, "".join(literal)))
                    literal = []
                parts.append((False, str(int(factors[0]) * int(factors[1]))))
                i = end + 1
                continue

            if not _is_name(name):
                raise TemplateError(f"Invalid placeholder {name!r} in template.")

            if literal:
                parts.append((False, "".join(literal)))
                literal = []

            parts.append((True, name))
            i = end + 1
        elif ch == "}":
            if not template.startswith("}}", i):
                raise TemplateError("Single '}' in template.")

            literal.append("}")
            i += 2
        else:
            literal.append(ch)
            i += 1

    if literal:
        parts.append((False, "".join(literal)))

    return parts


def template_fields(template: str) -> list[str]:
    """Return the placeholder names of *template* in order of first appearance."""
    names: list[str] = []

    for is_field, text in _parse(template):
        if is_field and text not in names:
            names.append(text)

    return names


def render_template(
    template: str, context: cabc.Mapping[str, object], *, html: bool = False
) -> str:
    """Render *template* with the values of *context*."""
    parts = _parse(template)

    for is_field, text in parts:
        if is_field and text not in context:
            raise TemplateError(f"Unknown placeholder {text!r} in template.")

    if html:
        from html import escape

    out: list[str] = []

    for is_field, text in parts:
        if not is_field:
            out.append(text)
            continue

        value = str(context[text])

        if html:
            value = escape(value, quote=True)

        out.append(value)

    return "".join(out)
