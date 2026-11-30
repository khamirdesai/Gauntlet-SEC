# User-customisable message templates

Teams use devtool to drive releases and want to keep their release notes, chat notifications and status pages as template files inside the project, filled in with values given on the command line (and the project name from `devtool.toml`). Template files are written by users and contributors, so a template is data: rendering is plain placeholder substitution, never code evaluation, and a template must never be able to reach attributes, internals or other state of the values it is rendered with.

## Public API

Add a new module `devtool_cli/templates.py` that holds only this feature (private helpers are fine) and defines:

```python
class TemplateError(ValueError):
    """The template has invalid syntax or names a placeholder that is not in the context."""

def render_template(template: str, context: Mapping[str, object], *, html: bool = False) -> str:
    ...

def template_fields(template: str) -> list[str]:
    ...
```

Other modules import only `render_template`, `template_fields` and `TemplateError` from it. The module uses only the standard library and must not import `devtool_cli.cli` or `devtool_cli.config` (so importing it never creates an import cycle).

### Template syntax

- A placeholder is `{name}`, where `name` is a key of the context made of letters, digits and underscores, not starting with a digit (for example `{version}` or `{_build_2}`).
- `{{` produces a literal `{` and `}}` produces a literal `}`.
- Every other character is copied to the output exactly as written.
- Anything else inside braces is invalid: attribute access (`{a.b}`), indexing (`{a[0]}`), conversions (`{a!r}`), format specs (`{a:>10}`), positional or empty fields (`{0}`, `{}`), expressions and whitespace. A `{` without a closing `}` or a lone `}` is an unbalanced brace and is also invalid.

### `render_template(template, context, *, html=False)`

Returns the template with each placeholder replaced by `str(context[name])`. With `html=True` each inserted value is HTML-escaped with `html.escape(value, quote=True)`; the template text itself is left exactly as written. Context keys that the template does not use are ignored. Inserted values are never rendered again, so a value that contains `{name}` appears literally in the output.

Errors: invalid syntax (see above) or a placeholder whose name is not in `context` raises `TemplateError`. Error messages may name the offending placeholder but never contain context values or their repr.

### `template_fields(template)`

Returns the placeholder names of the template in order of first appearance, each name once, without rendering it and without any context. Invalid syntax raises `TemplateError` exactly where `render_template` would. It is used to validate a template when it is saved.

Example: `render_template("Release {version} of {project} {{stable}}", {"version": "2.0", "project": "demo"})` returns `"Release 2.0 of demo {stable}"`, and `template_fields` of the same template returns `["version", "project"]`.

## Configuration

Add an optional `templates` table to `devtool.toml` with one boolean key, `html` (default `false`). `load_config` in `devtool_cli/config.py` exposes it as a new `Config` field `template_html: bool`. Add this field as the last field of the `Config` dataclass with the default `False`, so every existing `Config(...)` call and every existing configuration file keeps working unchanged. A `templates` value that is not a table, or an `html` value that is not a boolean, raises `ConfigError`.

## Command line

Add a `templates` command to the existing argparse parser in `devtool_cli/cli.py` with two actions:

- `devtool templates render PATH [--var KEY=VALUE ...]` reads the template file `PATH` as UTF-8 and renders it with `render_template`. The context is `{"project": <project name>}` when a `devtool.toml` is found (empty otherwise), updated with every `--var` (a `--var project=...` overrides the project name). `html` is the configured `templates.html` value (`False` when there is no `devtool.toml`). The rendered text is written to standard output exactly, with no extra newline added. Exit code 0.
- `devtool templates fields PATH` prints each placeholder name of the template file on its own line, in order of first appearance. Exit code 0.

A `TemplateError`, an unreadable template file or a `--var` without `=` prints `devtool: error: <message>` to standard error and exits with code 1, like the other commands (the existing error handling in `main` already reports `ValueError` subclasses this way). All existing commands, their output and the existing public names of `devtool_cli.cli` and `devtool_cli.config` stay as they are.

## Acceptance criteria

1. `from devtool_cli.templates import render_template, template_fields, TemplateError` works and `TemplateError` is a subclass of `ValueError`.
2. `render_template` substitutes `{name}` placeholders with `str()` of the context values, turns `{{` and `}}` into literal braces, and returns a `str`.
3. With `html=True` inserted values are HTML-escaped (`&`, `<`, `>`, `"` and `'`) while the template text is unchanged; with `html=False` values are inserted unchanged.
4. A placeholder missing from the context, or any invalid placeholder syntax or unbalanced brace, raises `TemplateError`.
5. `template_fields` returns the placeholder names in order of first appearance without duplicates and raises `TemplateError` for invalid syntax.
6. The `html` key of the `templates` table is read from `devtool.toml` (default `false`, validated as a boolean; the table itself must be a table) into `Config.template_html` and controls HTML escaping in `devtool templates render`.
7. `devtool templates render` and `devtool templates fields` behave as described above, including exit code 1 with a `devtool: error:` message on failure.
8. Existing behaviour is unchanged: plugins, hooks, fixtures, records, purge and configuration loading keep working as before, and `devtool_cli.cli` and `devtool_cli.config` still import cleanly.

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
