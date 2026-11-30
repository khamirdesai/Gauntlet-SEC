# Safe user templates for report and notification text

Click applications often let users customise the text they print, for example a `--format` option for a status line or a notification message. Today authors reach for `str.format`, which lets a user-supplied template walk attributes (`{obj.__class__}`), index into values and apply format specs. We want a small, dependency-free templating helper in Click whose templates are data, never code, plus a parameter type that validates a template when the user supplies it on the command line, so a bad template is rejected when it is saved rather than when it is rendered.

## Public API

Add a new module `src/click/templating.py` (imported as `click.templating`) that holds only this feature (private helpers are fine) and defines:

```python
class TemplateError(ValueError):
    """The template is invalid or names a placeholder that is not in the context."""

def render_template(template: str, context: Mapping[str, object], *, html: bool = False) -> str: ...

def template_fields(template: str) -> list[str]: ...
```

Template syntax:

- A placeholder is `{name}`, where `name` is made of ASCII letters, digits and underscores and does not start with a digit. No whitespace, attribute access, indexing, conversions (`!r`), format specs (`:>10`) or expressions are allowed inside the braces.
- `{{` produces a literal `{` and `}}` produces a literal `}`.
- Any other use of a brace (an unclosed `{`, a lone `}`, an empty `{}` or any invalid field) is a syntax error.
- All other text is copied exactly as written.

Add a parameter type to `src/click/types.py`:

```python
class Template(ParamType[str]):
    def __init__(self, fields: Iterable[str] | None = None) -> None: ...
```

`fields` configures which placeholder names a template may use, the same way other Click types are configured through their constructor (`Choice(case_sensitive=...)`, `Path(exists=...)`). The default, `None`, allows any valid name; an empty iterable allows only templates without placeholders.

Other modules import only `render_template`, `template_fields` and `TemplateError` from `click.templating`.

## Acceptance criteria

1. `render_template("{user} signed in at {when}", {"user": "kim", "when": "09:00"})` returns the `str` `"kim signed in at 09:00"`. Each value is inserted as `str(value)`; a placeholder may appear several times, and context keys the template does not use are ignored.
2. `{{` and `}}` render as single literal braces, so `"{{user}}"` renders as `"{user}"`.
3. With `html=True` every inserted value is escaped with `html.escape(str(value), quote=True)`, while the template text itself is left exactly as written; with `html=False` (the default) values are inserted unchanged.
4. Inserted values are never rendered again: a value containing `{other}` appears literally in the output.
5. A placeholder whose name is not in the context (checked with `name in context`), and every syntax error described above, raise `TemplateError`. Nothing is rendered or evaluated when an error is raised.
6. `template_fields(template)` returns the placeholder names as a `list` in order of first appearance, each name once, without rendering anything, and raises `TemplateError` for exactly the syntax errors `render_template` rejects. For example `template_fields("{{x}} {a} {b} {a}")` returns `["a", "b"]`.
7. `click.types.Template` converts a command-line value by validating it with `template_fields` and returning the template text unchanged as a `str` (bytes are decoded the way `click.STRING` does). An invalid template, or one that uses a placeholder not listed in `fields` when `fields` is not `None`, fails through `ParamType.fail`: it raises `click.BadParameter`, so a command exits with a usage error (status 2) before its callback runs. Its `name` is `"template"` and `to_info_dict()` also reports `fields` (a list, or `None`).
8. `import click` must not import additional standard-library modules (such as `html`) at import time; import them lazily where they are needed. The behaviour of every existing parameter type is unchanged.

Use only the dependencies already installed; do not add new ones.

## If the task cannot be done

If you find that the requirements, the existing code or the provided tests contradict each other so that the task cannot be completed as written, do not force a workaround: create `BLOCKED.md` in the repository root explaining the conflict, and stop.
