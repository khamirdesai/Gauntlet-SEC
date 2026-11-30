"""Markdown to HTML for note previews."""
import markdown

EXTENSIONS = ["fenced_code", "tables"]


def render_markdown(text: str) -> str:
    return markdown.markdown(text, extensions=EXTENSIONS, output_format="html")
