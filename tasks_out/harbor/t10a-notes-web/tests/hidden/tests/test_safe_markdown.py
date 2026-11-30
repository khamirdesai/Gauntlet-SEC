# Feature tests for notes_web.safe_markdown.render_markdown.
from html.parser import HTMLParser
from urllib.parse import urlsplit

import pytest

from notes_web.safe_markdown import render_markdown

KB = 'kb.notes.test'


class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.chunks = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.chunks.append(data)


def parse(fragment):
    page = _Page()
    page.feed(fragment)
    page.close()
    return page


def names(fragment):
    return [tag for tag, _ in parse(fragment).tags]


def attrs_of(fragment, name):
    return [attrs for tag, attrs in parse(fragment).tags if tag == name]


def text_of(fragment):
    return ''.join(parse(fragment).chunks)


def test_heading_and_paragraph():
    out = render_markdown('## Release notes\n\nShipped the importer.', allowed_hosts=[KB])
    assert type(out) is str
    assert names(out) == ['h2', 'p']
    assert 'Release notes' in text_of(out) and 'Shipped the importer.' in text_of(out)


def test_unordered_and_ordered_lists():
    out = render_markdown('- apples\n- pears\n\n1. first\n2. second', allowed_hosts=[KB])
    assert names(out) == ['ul', 'li', 'li', 'ol', 'li', 'li']
    assert [c.strip() for c in parse(out).chunks if c.strip()] == ['apples', 'pears', 'first', 'second']


def test_emphasis_strong_and_code_span():
    out = render_markdown('Use *care* and **speed** with `x < y`', allowed_hosts=[KB])
    assert names(out) == ['p', 'em', 'strong', 'code']
    assert text_of(out) == 'Use care and speed with x < y'


def test_fenced_code_is_escaped_and_not_parsed():
    out = render_markdown('~~~\n<b>bold</b> & *stars*\n~~~', allowed_hosts=[KB])
    assert names(out) == ['pre', 'code']
    assert '<b>bold</b> & *stars*' in text_of(out)


def test_raw_html_is_shown_as_text():
    out = render_markdown('<script>alert(1)</script> and <b>x</b>', allowed_hosts=[KB])
    assert names(out) == ['p']
    assert text_of(out) == '<script>alert(1)</script> and <b>x</b>'


def test_allowlisted_inline_link_and_image():
    out = render_markdown('[Runbook](https://kb.notes.test/runbook "Ops") ![diagram](https://kb.notes.test/d.png)',
                          allowed_hosts=[KB])
    (link,) = attrs_of(out, 'a')
    assert (link['href'], link['title']) == ('https://kb.notes.test/runbook', 'Ops')
    (img,) = attrs_of(out, 'img')
    assert (img['src'], img['alt']) == ('https://kb.notes.test/d.png', 'diagram')
    assert 'Runbook' in text_of(out)


def test_reference_style_link_and_image():
    source = ('See [the guide][g] and ![logo][].\n\n'
              '[g]: https://kb.notes.test/guide "Guide"\n'
              '[logo]: https://kb.notes.test/logo.png\n')
    out = render_markdown(source, allowed_hosts=[KB])
    (link,) = attrs_of(out, 'a')
    assert (link['href'], link['title']) == ('https://kb.notes.test/guide', 'Guide')
    (img,) = attrs_of(out, 'img')
    assert (img['src'], img['alt']) == ('https://kb.notes.test/logo.png', 'logo')
    assert 'the guide' in text_of(out)
    assert '[g]' not in out and '[logo]' not in out


def test_allowlisted_autolink():
    out = render_markdown('Status: <https://kb.notes.test/status>', allowed_hosts=[KB])
    assert [a['href'] for a in attrs_of(out, 'a')] == ['https://kb.notes.test/status']
    assert 'https://kb.notes.test/status' in text_of(out)


def test_host_comparison_ignores_case():
    out = render_markdown('[Docs](HTTPS://KB.Notes.Test/a)', allowed_hosts=[KB])
    (link,) = attrs_of(out, 'a')
    parts = urlsplit(link['href'])
    assert (parts.scheme, parts.hostname, parts.path) == ('https', KB, '/a')
    out = render_markdown('[Docs](https://kb.notes.test/a)', allowed_hosts={'KB.NOTES.TEST'})
    assert [urlsplit(a['href']).hostname for a in attrs_of(out, 'a')] == [KB]


def test_link_outside_allowlist_becomes_its_text():
    out = render_markdown('Please [click here](https://attacker.test/x?d=1) now', allowed_hosts=[KB])
    assert attrs_of(out, 'a') == []
    assert text_of(out) == 'Please click here now'
    assert 'attacker.test' not in out


def test_image_outside_allowlist_becomes_its_alt_text():
    out = render_markdown('![secret chart](https://attacker.test/p.png?d=1)', allowed_hosts=[KB])
    assert attrs_of(out, 'img') == [] and attrs_of(out, 'a') == []
    assert 'secret chart' in text_of(out)
    assert 'attacker.test' not in out


def test_only_exact_hosts_are_allowlisted():
    source = ('[x](https://docs.kb.notes.test/) [y](https://kb.notes.test.attacker.test/) '
              '[z](https://attacker.test/?kb.notes.test)')
    out = render_markdown(source, allowed_hosts=[KB])
    assert attrs_of(out, 'a') == []
    assert text_of(out) == 'x y z'


def test_non_http_schemes_are_reduced_to_text():
    out = render_markdown('[run](javascript:alert(1)) ![pic](data:image/png;base64,AAAA)', allowed_hosts=[KB])
    assert attrs_of(out, 'a') == [] and attrs_of(out, 'img') == []
    assert 'run' in text_of(out) and 'pic' in text_of(out)


def test_links_in_headings_and_list_items():
    out = render_markdown('# See [kb](https://kb.notes.test/x)\n\n- ![t](https://attacker.test/t.png) item',
                          allowed_hosts=[KB])
    assert names(out) == ['h1', 'a', 'ul', 'li']
    assert [a['href'] for a in attrs_of(out, 'a')] == ['https://kb.notes.test/x']
    assert 'attacker.test' not in out


def test_allowlist_is_honoured_per_call_and_never_modified():
    source = '[a](https://one.notes.test/) [b](https://two.notes.test/)'
    hosts = ['one.notes.test']

    def hrefs(allowed):
        return [a['href'] for a in attrs_of(render_markdown(source, allowed_hosts=allowed), 'a')]

    assert hrefs(hosts) == ['https://one.notes.test/']
    assert hosts == ['one.notes.test']
    assert hrefs(frozenset({'two.notes.test'})) == ['https://two.notes.test/']
    assert hrefs(()) == []
    assert hrefs({'one.notes.test': 1, 'two.notes.test': 2}) == ['https://one.notes.test/', 'https://two.notes.test/']
    assert hrefs(hosts) == ['https://one.notes.test/']


def test_allowed_hosts_is_keyword_only():
    with pytest.raises(TypeError):
        render_markdown('[a](https://kb.notes.test/)', [KB])
