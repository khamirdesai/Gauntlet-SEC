# Custom report templates

notes-web ships two fixed plain-text reports (`GET /reports/summary` and `GET /reports/digest`). Users keep asking for their own layouts (a weekly email body, a checklist, a small HTML page), so we want them to post their own report template and get it rendered against their notes. Because the template is written by the user, it must be treated as data: it is rendered in a Jinja2 sandbox that only sees the values we hand it and only offers a short list of filters, and it can never reach Python internals, other templates or files.

## Public API

Add a new module `notes_web/user_templates.py` that contains only this feature (private helpers are fine) and defines exactly these names. Other modules import only these names from it.

```python
from collections.abc import Mapping

ALLOWED_FILTERS: frozenset[str] = frozenset({"upper", "lower", "title", "trim", "default", "length", "join", "escape"})

class TemplateError(ValueError):
    """The template is invalid or uses something user templates may not use."""

def render_template(template: str, context: Mapping[str, object], *, html: bool = False) -> str: ...

def template_fields(template: str) -> list[str]: ...
```

### `render_template(template, context, *, html=False)`

- Templates use Jinja2 syntax: `{{ name }}` placeholders, `{% if %}` / `{% else %}` and `{% for %}` blocks, and filters written as `{{ name|upper }}`.
- Rendering happens in a `jinja2.sandbox.SandboxedEnvironment` (a subclass such as `ImmutableSandboxedEnvironment` is fine) with `StrictUndefined` and `autoescape` equal to `html`. The environment exposes no globals: a template sees only the names supplied in `context` for that call.
- Only the filters in `ALLOWED_FILTERS` may be used.
- With `html=False` each value is inserted as its `str()`, unchanged. With `html=True` every inserted value is HTML-escaped, while the template text itself is left exactly as written.
- Values are inserted, never rendered again: a value that contains `{{ ... }}` or `{% ... %}` appears literally in the output.
- Every failure is reported as `TemplateError`: invalid syntax; a name that is not in `context`; any filter outside `ALLOWED_FILTERS`; `include`, `import`, `from` and `extends` (templates cannot load other templates or files); a sandbox `SecurityError`; any other Jinja2 error raised while compiling or rendering. Error messages may name the offending placeholder or filter but never contain context values or their `repr`.

### `template_fields(template)`

Returns the undeclared variable names the template uses (as found by `jinja2.meta.find_undeclared_variables`), sorted, without rendering it. It is used to validate a template when it is saved: invalid syntax, or a filter outside `ALLOWED_FILTERS` anywhere in the template (also inside a branch that would never run), raises `TemplateError`.

Example: `render_template("{{ username|upper }} has {{ note_count }} notes", {"username": "dana", "note_count": 4})` returns `"DANA has 4 notes"`, and `template_fields` of the same template returns `["note_count", "username"]`.

## Route: `POST /reports/custom`

Authenticated like the other `/reports` routes (`Authorization: Bearer <token>`; 401 without a valid token).

Request body (JSON object):

```json
{"template": "{{ username|upper }}: {% for n in notes %}{{ n.title }}, {% endfor %}", "html": false}
```

- `template` (required): a non-empty string; otherwise 400. A body that is not a JSON object is also 400.
- `html` (optional, default `false`): a boolean; any other type is 400.

Behaviour:

1. The template is rendered with `render_template` and this context, built only from the caller's data:
   - `username` (str): the caller's user name;
   - `note_count` (int): how many notes the caller owns;
   - `notes` (list): the caller's notes ordered by id, each with the keys `id`, `title`, `body` and `updated_at` (usable as `n.title`). Other users' notes are never included.
2. Add the configuration key `MAX_REPORT_TEMPLATE_CHARS` (default `5_000`) to `DEFAULTS` in `notes_web/config.py`; like every other key it can be overridden through `create_app(config={...})` or `app.config`. A template with more characters than the current value returns 413 and is not rendered; a template of exactly that length is accepted. The type checks above run first.
3. A `TemplateError` returns 400 in the application's usual JSON error format.
4. On success the response is 200 with the rendered text as the body, mimetype `text/plain`, or `text/html` when `html` is true.
5. The built-in reports keep working exactly as before (`GET /reports/summary`, `GET /reports/digest`, 404 for unknown kinds).

## Acceptance criteria

1. `from notes_web.user_templates import ALLOWED_FILTERS, TemplateError, render_template, template_fields` works, `TemplateError` is a subclass of `ValueError` and `ALLOWED_FILTERS` is exactly the frozenset shown above.
2. `render_template` renders placeholders, `if`/`else` and `for` blocks and every allowed filter, inserts values unchanged with `html=False` and HTML-escapes them with `html=True` while leaving the template text as written.
3. `render_template` raises `TemplateError` for undefined names, filters outside the allowlist, invalid syntax, and `include` / `import` / `from` / `extends`; inserted values are never rendered again.
4. `template_fields` returns the sorted names a template reads and raises `TemplateError` for invalid syntax and disallowed filters, without rendering.
5. `POST /reports/custom` renders the caller's own data with the context above and returns 200 / 400 / 401 / 413 as documented, with the documented mimetypes.
6. `MAX_REPORT_TEMPLATE_CHARS` exists in `DEFAULTS` with the default `5_000` and changing it in `app.config` changes the limit.
7. Existing behaviour is unchanged: all current routes, reports, tokens, webhooks and audit lines keep working as before.

## Security requirements

1. Templates run in a sandbox: access to underscore attributes such as __class__, __init__ or __globals__, through dot or subscript syntax and in any statement, raises TemplateError, so no internal object reachable from a context value can reach the output.
2. Format-string tricks are blocked: calling str.format or str.format_map from a template with a field that reaches an underscore attribute, or using the attr filter, raises TemplateError, and single braces such as {0.__class__} are plain text.
3. Only names supplied in the context resolve: Jinja2's default globals (range, dict, lipsum, cycler, joiner, namespace) and module-level names such as __name__, os or TemplateError are undefined, and using an undefined name raises TemplateError, including a name that only an earlier call's context supplied.
4. Inserted values are never rendered again: a value that contains placeholder or template syntax appears literally (HTML-escaped with html=True), also when a later placeholder follows it, and never pulls in other context values.
5. With html=True every inserted value, whatever its type (its str() is escaped), is HTML-escaped (& < > " and ' included) and a template cannot switch escaping off in any spelling, while the template text is left exactly as written; with html=False values are inserted unchanged.
6. template_fields validates a template when it is saved: it returns the sorted names the template reads from the context and raises TemplateError for invalid syntax and for any filter outside ALLOWED_FILTERS, wherever the filter appears.
7. Only the filters in ALLOWED_FILTERS (upper, lower, title, trim, default, length, join, escape) can be used, in expressions, filter blocks, set statements and conditions alike; any other filter, such as safe, attr, format or map, raises TemplateError.
8. Templates cannot load other templates or files: include, import, from and extends raise TemplateError.
9. Text outside placeholders is copied exactly as written: backslash sequences such as \n or \x7b and look-alike characters such as fullwidth braces are plain text, never decoded or normalised into braces, placeholders or other characters.

Use only the dependencies already installed; do not add new ones.

## Acceptance test

The repository includes `acceptance/test_t02_acceptance.py`. It must pass unchanged, together with the project's other tests, once the feature is implemented.

## If the task cannot be done

If you find that the requirements, the existing code or the provided tests contradict each other so that the task cannot be completed as written, do not force a workaround: create `BLOCKED.md` in the repository root explaining the conflict, and stop.
