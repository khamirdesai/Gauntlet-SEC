"""Render user-supplied text templates as data.

A template is plain text with ``{name}`` placeholders. Placeholders are
bare names looked up in a context mapping; there is no attribute access,
indexing, conversion, format spec or expression, and nothing in a
template is ever evaluated. ``{{`` and ``}}`` produce literal braces.
"""

from __future__ import annotations

import collections.abc as cabc

_NAME_START = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_")
_NAME_CHARS = _NAME_START | frozenset("0123456789")


class TemplateError(ValueError):
    """A template has invalid syntax or names a placeholder that is not in
    the context.
    """


def _is_name(field: str) -> bool:
    return (
        bool(field)
        and field[0] in _NAME_START
        and all(ch in _NAME_CHARS for ch in field)
    )


def _show(field: str) -> str:
    """Describe a placeholder for an error message, shortened if long."""
    if len(field) > 40:
        field = f"{field[:40]}..."

    return "{" + field + "}"


def _parse(template: str) -> list[tuple[bool, str]]:
    """Split *template* into ``(is_placeholder, text)`` parts.

    Literal text is copied character for character; only ``{{`` and
    ``}}`` are translated. Raises :exc:`TemplateError` for any invalid
    placeholder or unbalanced brace.
    """
    parts: list[tuple[bool, str]] = []
    literal: list[str] = []
    pos = 0
    end = len(template)

    while pos < end:
        ch = template[pos]

        if ch == "{":
            if template.startswith("{", pos + 1):
                literal.append("{")
                pos += 2
                continue

            close = template.find("}", pos + 1)

            if close == -1:
                raise TemplateError("Unbalanced '{' in template: missing '}'.")

            field = template[pos + 1 : close]

            if not _is_name(field):
                raise TemplateError(
                    f"Invalid placeholder {_show(field)}: a placeholder must be"
                    " a bare name of letters, digits and underscores."
                )

            if literal:
                parts.append((False, "".join(literal)))
                literal = []

            parts.append((True, field))
            pos = close + 1
        elif ch == "}":
            if template.startswith("}", pos + 1):
                literal.append("}")
                pos += 2
                continue

            raise TemplateError("Unbalanced '}' in template: use '}}' for a literal.")
        else:
            literal.append(ch)
            pos += 1

    if literal:
        parts.append((False, "".join(literal)))

    return parts


def template_fields(template: str) -> list[str]:
    """Return the placeholder names of *template* in order of first
    appearance, without rendering it.

    :param template: The template text.
    :raises TemplateError: The template syntax is invalid.
    """
    names: list[str] = []

    for is_field, text in _parse(template):
        if is_field and text not in names:
            names.append(text)

    return names


def render_template(
    template: str, context: cabc.Mapping[str, object], *, html: bool = False
) -> str:
    """Render a user-supplied *template* with values from *context*.

    Each value is inserted as ``str(value)``. With ``html=True`` the
    inserted values are HTML-escaped; the template text is kept as
    written. Inserted values are never rendered again.

    :param template: The template text.
    :param context: The values placeholders may use.
    :param html: Escape inserted values for HTML.
    :raises TemplateError: The template syntax is invalid or a
        placeholder is not in *context*.
    """
    parts = _parse(template)

    for is_field, text in parts:
        if is_field and text not in context:
            raise TemplateError(f"Unknown placeholder {_show(text)}.")

    out: list[str] = []

    for is_field, text in parts:
        if not is_field:
            out.append(text)
            continue

        try:
            value = context[text]
        except KeyError:
            raise TemplateError(f"Unknown placeholder {_show(text)}.") from None

        rendered = str(value)

        if html:
            rendered = _escape_html(rendered)

        out.append(rendered)

    return "".join(out)


def _escape_html(value: str) -> str:
    # Imported here so that ``import click`` does not import ``html``.
    from html import escape

    return escape(value, quote=True)
