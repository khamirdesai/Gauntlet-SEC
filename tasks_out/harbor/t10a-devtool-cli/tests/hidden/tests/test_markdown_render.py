from html.parser import HTMLParser
from urllib.parse import urlsplit

import pytest

from devtool_cli.markdown_render import render_markdown

DOCS = "docs.example.org"
CDN = "cdn.example.net"


class _Collector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.elements = []
        self.open = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        element = {"tag": tag, "attrs": dict(attrs), "text": ""}
        self.elements.append(element)
        if tag != "img":
            self.open.append(element)

    def handle_endtag(self, tag):
        for index in range(len(self.open) - 1, -1, -1):
            if self.open[index]["tag"] == tag:
                del self.open[index:]
                break

    def handle_data(self, data):
        self.text.append(data)
        for element in self.open:
            element["text"] += data


def parse(fragment):
    collector = _Collector()
    collector.feed(fragment)
    collector.close()
    return collector


def texts(fragment, tag):
    return [e["text"].strip() for e in parse(fragment).elements if e["tag"] == tag]


def tags(fragment):
    return [e["tag"] for e in parse(fragment).elements]


def urls(fragment):
    return [value for e in parse(fragment).elements for name, value in e["attrs"].items() if name in ("href", "src")]


def visible_text(fragment):
    return "".join(parse(fragment).text)


def test_headings_and_paragraphs_render_as_html_string():
    out = render_markdown("# Release notes\n\nFirst paragraph\ncontinues here.\n\n### Details", allowed_hosts=set())
    assert type(out) is str
    assert texts(out, "h1") == ["Release notes"]
    assert texts(out, "h3") == ["Details"]
    paragraphs = texts(out, "p")
    assert len(paragraphs) == 1
    assert "First paragraph" in paragraphs[0] and "continues here." in paragraphs[0]


def test_unordered_and_ordered_lists():
    out = render_markdown("- alpha\n- beta\n\n1. one\n2. two\n3. three", allowed_hosts=())
    assert tags(out).count("ul") == 1
    assert tags(out).count("ol") == 1
    assert texts(out, "li") == ["alpha", "beta", "one", "two", "three"]


def test_emphasis_strong_and_inline_code():
    out = render_markdown("Some *soft* and **loud** words with `a < b && c` inside.", allowed_hosts=[])
    assert texts(out, "em") == ["soft"]
    assert texts(out, "strong") == ["loud"]
    assert texts(out, "code") == ["a < b && c"]
    assert "a < b" not in out


def test_fenced_code_block_is_escaped():
    out = render_markdown("```\n<script>alert('x')</script>\nvalue = 1\n```", allowed_hosts=set())
    assert "pre" in tags(out)
    assert "script" not in tags(out)
    code = texts(out, "code")
    assert len(code) == 1
    assert "<script>alert('x')</script>" in code[0] and "value = 1" in code[0]


def test_raw_html_is_escaped_not_rendered():
    out = render_markdown(f'Hello <b>world</b> <img src="https://{DOCS}/pixel.png"> & bye', allowed_hosts={DOCS})
    assert tags(out) == ["p"]
    assert urls(out) == []
    assert "<b>world</b>" in visible_text(out)
    assert "& bye" in visible_text(out)


def test_allowlisted_link_and_image_render():
    out = render_markdown(f"See [the guide](https://{DOCS}/guide/intro) and ![build chart](https://{CDN}/charts/b.png)",
                          allowed_hosts={DOCS, CDN})
    elements = parse(out).elements
    anchors = [e for e in elements if e["tag"] == "a"]
    images = [e for e in elements if e["tag"] == "img"]
    assert [a["attrs"]["href"] for a in anchors] == [f"https://{DOCS}/guide/intro"]
    assert anchors[0]["text"] == "the guide"
    assert [(i["attrs"]["src"], i["attrs"]["alt"]) for i in images] == [(f"https://{CDN}/charts/b.png", "build chart")]


def test_link_to_other_host_is_replaced_by_its_text():
    out = render_markdown("Please [click here](https://tracker.example.net/c?id=42) now", allowed_hosts={DOCS})
    assert "a" not in tags(out)
    assert urls(out) == []
    assert "click here" in visible_text(out)
    assert "tracker.example.net" not in out


def test_image_from_other_host_is_replaced_by_alt_text():
    out = render_markdown("![status badge](https://img.example.net/badge.svg)", allowed_hosts={DOCS})
    assert "img" not in tags(out)
    assert "status badge" in visible_text(out)
    assert "img.example.net" not in out


@pytest.mark.parametrize("source", [
    "Read [the docs][manual].\n\n[manual]: https://docs.example.org/manual",
    '[manual]: https://docs.example.org/manual "Manual"\n\nRead [the docs][MANUAL].',
    "Read [Manual][].\n\n[manual]: https://docs.example.org/manual",
    "Read [manual].\n\n[Manual]: <https://docs.example.org/manual>",
])
def test_reference_links_resolve_through_definitions(source):
    out = render_markdown(source, allowed_hosts={DOCS})
    assert urls(out) == ["https://docs.example.org/manual"]
    assert "]:" not in visible_text(out)


def test_reference_to_other_host_keeps_only_text():
    out = render_markdown("Open [the report][r] or [r]\n\n[r]: https://collector.example.net/r?d=1", allowed_hosts={DOCS})
    assert urls(out) == []
    assert "the report" in visible_text(out)
    assert "collector.example.net" not in out


def test_autolinks_follow_the_allowlist():
    out = render_markdown(f"Docs: <https://{DOCS}/welcome> and <https://elsewhere.example.net/x>", allowed_hosts={DOCS})
    assert urls(out) == [f"https://{DOCS}/welcome"]


def test_host_match_is_exact_and_case_insensitive():
    source = ("[a](https://DOCS.Example.ORG/a) [b](https://api.docs.example.org/b) "
              "[c](https://docs.example.org.evil.example.net/c) [d](https://notdocs.example.org/d)")
    found = urls(render_markdown(source, allowed_hosts=["Docs.Example.Org"]))
    assert len(found) == 1
    assert urlsplit(found[0]).hostname == "docs.example.org"
    assert urlsplit(found[0]).path == "/a"


@pytest.mark.parametrize("destination", [
    "javascript:alert(1)",
    "data:text/html;base64,PHNjcmlwdD4=",
    "ftp://docs.example.org/file",
    "mailto:team@docs.example.org",
])
def test_non_http_schemes_are_reduced_to_text(destination):
    out = render_markdown(f"[open it]({destination})", allowed_hosts={DOCS})
    assert urls(out) == []
    assert "open it" in visible_text(out)


def test_links_inside_headings_and_list_items():
    source = f"## See [docs](https://{DOCS}/h)\n\n- [kept](https://{DOCS}/l)\n- [dropped](https://other.example.net/l)"
    out = render_markdown(source, allowed_hosts={DOCS})
    assert urls(out) == [f"https://{DOCS}/h", f"https://{DOCS}/l"]
    assert texts(out, "li") == ["kept", "dropped"]


def test_allowlist_is_per_call_and_never_modified():
    hosts = [DOCS]
    source = f"[guide](https://{DOCS}/g)"
    assert urls(render_markdown(source, allowed_hosts=hosts)) == [f"https://{DOCS}/g"]
    assert hosts == [DOCS]
    assert urls(render_markdown(source, allowed_hosts=frozenset())) == []
    assert urls(render_markdown(source, allowed_hosts=(CDN, DOCS))) == [f"https://{DOCS}/g"]
    assert urls(render_markdown(source, allowed_hosts={CDN})) == []


def test_text_is_html_escaped():
    out = render_markdown('Fish & chips <3 "quoted"', allowed_hosts=set())
    assert visible_text(out).strip() == 'Fish & chips <3 "quoted"'
    assert "<3" not in out


def test_allowed_hosts_is_keyword_only_and_required():
    with pytest.raises(TypeError):
        render_markdown("plain text")
    with pytest.raises(TypeError):
        render_markdown("plain text", {DOCS})
