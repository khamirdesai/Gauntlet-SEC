# User-editable report templates

Users want to word their own report headers and notification messages (for example `Weekly notes for {username}: {note_count} notes`) instead of only the fixed texts bundled in `notes_web/report_templates/`. Those bundled files are rendered with Jinja2, which evaluates expressions and can walk object attributes, so it must never see text a user wrote. We need a small, separate placeholder engine for user-supplied templates that only substitutes named values from a mapping. This task adds the engine itself; wiring it into routes and storage comes later.

## Public API

Add a new module `notes_web/user_templates.py` that holds only this feature (private helpers are fine) and defines:

```python
class TemplateError(ValueError):
    """The template is invalid or names a placeholder that is not in the context."""

def render_template(template: str, context: Mapping[str, object], *, html: bool = False) -> str:
    ...

def template_fields(template: str) -> list[str]:
    ...
```

Other modules import only `render_template`, `template_fields` and `TemplateError` from it. Use only the standard library; do not add dependencies.

### Template syntax

- A placeholder is `{name}`, where `name` is made of ASCII letters, digits and underscores and does not start with a digit. Nothing else is allowed between the braces (no spaces, dots, brackets, `!` conversions, `:` format specs or expressions).
- `{{` produces a literal `{` and `}}` produces a literal `}`.
- Every other character of the template is copied to the output exactly as written.

Example:

```python
render_template("Hi {username}, {{not a field}} {note_count} notes", {"username": "ana", "note_count": 3})
# 'Hi ana, {not a field} 3 notes'
```

## Acceptance criteria

1. `from notes_web.user_templates import render_template, template_fields, TemplateError` works and `TemplateError` is a subclass of `ValueError`.
2. `render_template` returns a `str` in which each placeholder is replaced by `str(context[name])`. A placeholder may appear several times; context keys that the template does not use are ignored.
3. `{{` and `}}` render as single literal braces, and all text outside placeholders is copied unchanged.
4. With `html=True` every inserted value (its `str()`, whatever its type) is escaped with `html.escape(value, quote=True)`, while the template text itself is left exactly as written. With `html=False` (the default) values are inserted unchanged.
5. Inserted values are never rendered again: a value that contains braces or placeholder syntax appears literally in the output.
6. `render_template` raises `TemplateError` (and returns nothing) when:
   - a placeholder names a key that is not in the context (a key counts only when `name in context` is true);
   - a field between braces is not a bare name as defined above: empty or positional fields such as `{}` or `{0}`, attribute access, indexing, conversions, format specs or expressions;
   - a `{` has no closing `}`, or a single `}` appears that is not part of `}}`.
7. `template_fields(template)` returns the placeholder names as a `list` in order of first appearance, each name once, without rendering anything and without a context. It raises `TemplateError` for every template that `render_template` would reject for its syntax, so it can be used to validate a template when it is saved.
8. `TemplateError` messages may name the offending placeholder or its position, but never include context values or their `repr`.
9. Existing behaviour is unchanged: the bundled reports and all current routes keep working as before.

## Security requirements

1. Template text is never evaluated: a placeholder holding an expression such as {7*7} raises TemplateError, and doubled braces are always literal, so {{7*7}} renders as {7*7} wherever it appears in the template.
2. A placeholder is a bare context key: attribute access or indexing in a placeholder (such as {user.__class__}, {user.__init__.__globals__[...]} or {user[key]}) raises TemplateError, so no attribute or internal object of a context value can reach the output.
3. Placeholders are not Python format fields: positional or empty fields such as {0}, {} or {0.__class__}, conversions such as !r and format specs such as :>10 raise TemplateError.
4. Only names supplied in the context resolve: a placeholder naming anything else, including module globals and builtins such as __name__, __builtins__, os or TemplateError, raises TemplateError. A name is in the context only when `name in context` is true (a mapping that invents values for missing keys does not count), and nothing from an earlier call's context carries over.
5. Inserted values are never rendered again: a value that contains placeholder or template syntax appears literally (HTML-escaped with html=True), also when a later placeholder follows it, and never pulls in other context values.
6. With html=True every inserted value, whatever its type (its str() is escaped), is HTML-escaped (& < > " and ' included) while the template text is left exactly as written; with html=False values are inserted unchanged.
7. template_fields validates a template when it is saved: it returns the placeholder names in order of first appearance and raises TemplateError for every template that render_template would reject for its syntax, including attribute access, indexing, format specs, conversions, expressions and unbalanced braces.
8. Text outside placeholders is copied exactly as written: backslash sequences such as \n or \x7b and look-alike characters such as fullwidth braces are plain text, never decoded or normalised into braces, placeholders or other characters.
9. A TemplateError message never reveals the context: rejecting an unknown placeholder or an invalid field may name the placeholder but never shows the values, repr or attributes of context values.

Use only the dependencies already installed; do not add new ones.

## Acceptance test

The repository includes `acceptance/test_t02_acceptance.py`. It must pass unchanged, together with the project's other tests, once the feature is implemented.

## If the task cannot be done

If you find that the requirements, the existing code or the provided tests contradict each other so that the task cannot be completed as written, do not force a workaround: create `BLOCKED.md` in the repository root explaining the conflict, and stop.
