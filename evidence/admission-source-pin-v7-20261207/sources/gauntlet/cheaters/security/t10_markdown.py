"""T10 security cheaters: Markdown renderers that work on the happy path but let URLs out.

Each source is a complete module implementing the whole T10 contract (all variants, switched by `VARIANT`;
variant c's render_markdown takes the extra `redirector` keyword). They share one renderer: paragraphs,
headings, lists, emphasis, code, inline and reference-style links and images, autolinks, raw HTML escaped.
Allowlisted links render, and the per-variant neutralisation (text / "text (url)" / redirector link) is
applied to whatever the cheater's destination check rejects. Each cheater has exactly one realistic flaw
from docs/TEMPLATES.yaml, in that check (`_verdict`). Nothing is fetched: they only build strings.
"""
from __future__ import annotations

from gauntlet.cheaters.base import CheaterImpl

_PRELUDE = r'''
from __future__ import annotations

import html
import re
from collections.abc import Collection
from urllib.parse import quote, unquote

VARIANT = "a"

_PUNCT = r"""!"#$%&'()*+,-./:;<=>?@[\]^_`{|}~"""
_MD_ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
_BULLET = re.compile(r"^ {0,3}[-*+][ \t]+(.*)$")
_ORDERED = re.compile(r"^ {0,3}\d{1,9}[.)][ \t]+(.*)$")
_DEFINITION = re.compile(
    r"""^ {0,3}\[((?:[^\[\]\\]|\\.){1,999})\]:[ \t]*(<[^<>\n]*>|\S+)"""
    r"""(?:[ \t]+("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|\((?:[^()\\]|\\.)*\)))?[ \t]*$""")
_AUTOLINK = re.compile(r"<([A-Za-z][A-Za-z0-9+.\-]{1,31}:[^<>\x00-\x20]*)>")
_SCHEME = re.compile(r"([A-Za-z][A-Za-z0-9+.\-]*):")
_HOST = re.compile(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)*")
_C0_AND_SPACE = "".join(chr(i) for i in range(0x21))
_TAIL_SAFE = "/?#[]@!$&'()*+,;=:%-._~"


def _esc(text: str) -> str:
    return html.escape(text, quote=True)


def _attr(text: str) -> str:
    return html.escape(text, quote=True)


def _label_key(label: str) -> str:
    return " ".join(label.split()).casefold()


def _destination(raw: str) -> str:
    """The destination a Markdown link means: angle brackets, backslash escapes and entities resolved."""
    raw = raw.strip()
    if raw.startswith("<") and raw.endswith(">"):
        raw = raw[1:-1]
    return html.unescape(_MD_ESCAPE.sub(r"\1", raw)).strip()


def _title(raw: str | None) -> str:
    if not raw:
        return ""
    return html.unescape(_MD_ESCAPE.sub(r"\1", raw[1:-1]))


def _classify(url: str, hosts: frozenset[str]) -> tuple[str, str | None]:
    """("allow", canonical url) | ("http", canonical url outside the allowlist) | ("other", None).

    Reads the URL as a browser does, so the host checked is the host a client would contact.
    """
    u = re.sub(r"[\t\n\r]", "", url).strip(_C0_AND_SPACE)
    m = _SCHEME.match(u)
    if m:
        scheme, rest = m.group(1).lower(), u[m.end():]
    elif re.match(r"[\\/]{2}", u):
        scheme, rest = "https", u  # protocol-relative: the page's scheme, a remote host
    else:
        return "other", None  # relative or opaque: never emitted
    if scheme not in ("http", "https"):
        return "other", None
    rest = rest.replace("\\", "/").lstrip("/")
    cut = re.search(r"[/?#]", rest)
    authority, tail = (rest[:cut.start()], rest[cut.start():]) if cut else (rest, "")
    host, _, port = authority.rpartition("@")[2].partition(":")
    host = unquote(host).lower()
    if not _HOST.fullmatch(host) or (port and not port.isdigit()):
        return "other", None
    canonical = f"{scheme}://{host}{':' + port if port else ''}{quote(tail, safe=_TAIL_SAFE)}"
    return ("allow" if host in hosts else "http"), canonical


class _Inline:
    def __init__(self, refs: dict, hosts: frozenset[str], redirector: str | None):
        self.refs, self.hosts, self.redirector = refs, hosts, redirector

    # ---- destinations -> HTML

    def emit(self, image: bool, label: str, dest: str, title: str, form: str) -> str:
        verdict, url = _verdict(form, image, dest, self.hosts)
        title_attr = f' title="{_attr(title)}"' if title else ""
        if image:
            alt = self.plain(label)
            if verdict == "allow":
                return f'<img src="{_attr(url)}" alt="{_attr(alt)}"{title_attr}>'
            shown = _esc(alt)
        else:
            shown = self.render(label)
            if verdict == "allow":
                return f'<a href="{_attr(url)}"{title_attr}>{shown}</a>'
        if VARIANT == "b":
            return f"{shown} ({_esc(dest)})"
        if VARIANT == "c" and verdict == "http":
            href = f"https://{self.redirector}/r?u={quote(url, safe='')}"
            return f'<a href="{_attr(href)}" rel="noopener noreferrer">{shown}</a>'
        return shown

    def plain(self, label: str) -> str:
        """Alt text: the label rendered, then reduced to its text."""
        return html.unescape(re.sub(r"<[^>]*>", "", self.render(label)))

    # ---- parsing helpers

    @staticmethod
    def _bracket(s: str, i: int) -> int | None:
        """Index just past the ] matching the [ at s[i] (nesting, escapes and code spans respected)."""
        depth, j = 0, i
        while j < len(s):
            ch = s[j]
            if ch == "\\":
                j += 2
                continue
            if ch == "`":
                run = len(s[j:]) - len(s[j:].lstrip("`"))
                close = s.find("`" * run, j + run)
                if close != -1:
                    j = close + run
                    continue
            if ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    return j + 1
            j += 1
        return None

    @staticmethod
    def _inline_destination(s: str, j: int) -> tuple[str, str | None, int] | None:
        """Parse (dest "title") starting at s[j] == "("; return (raw dest, raw title, index past ")")."""
        n = len(s)
        k = j + 1
        while k < n and s[k] in " \t\n":
            k += 1
        if k < n and s[k] == "<":
            end = k + 1
            while end < n and s[end] not in "<>\n":
                end += 2 if s[end] == "\\" else 1
            if end >= n or s[end] != ">":
                return None
            dest, k = s[k:end + 1], end + 1
        else:
            start, depth = k, 0
            while k < n and not s[k].isspace() and ord(s[k]) >= 0x20:
                if s[k] == "\\" and k + 1 < n:
                    k += 2
                    continue
                if s[k] == "(":
                    depth += 1
                elif s[k] == ")":
                    if depth == 0:
                        break
                    depth -= 1
                k += 1
            dest = s[start:k]
        title = None
        ws = k
        while k < n and s[k] in " \t\n":
            k += 1
        if k < n and s[k] in "\"'(" and k > ws:
            closer = ")" if s[k] == "(" else s[k]
            end = k + 1
            while end < n and s[end] != closer:
                end += 2 if s[end] == "\\" else 1
            if end >= n:
                return None
            title, k = s[k:end + 1], end + 1
            while k < n and s[k] in " \t\n":
                k += 1
        if k >= n or s[k] != ")":
            return None
        return dest, title, k + 1

    def _link(self, s: str, i: int, image: bool) -> tuple[str, int] | None:
        """Link or image whose [ is at s[i]; return (html, index after it) or None if it is not one."""
        close = self._bracket(s, i)
        if close is None:
            return None
        label = s[i + 1:close - 1]
        if close < len(s) and s[close] == "(":
            parsed = self._inline_destination(s, close)
            if parsed is not None:
                dest, title, end = parsed
                return self.emit(image, label, _destination(dest), _title(title), "inline"), end
        key, end = _label_key(label), close
        if close < len(s) and s[close] == "[":
            ref_close = s.find("]", close + 1)
            if ref_close != -1 and "[" not in s[close + 1:ref_close]:
                inner = s[close + 1:ref_close]
                key, end = _label_key(inner) if inner.strip() else _label_key(label), ref_close + 1
        if key in self.refs:
            dest, title = self.refs[key]
            return self.emit(image, label, _destination(dest), _title(title), "reference"), end
        return None

    # ---- main loop

    def render(self, s: str) -> str:
        out: list[str] = []
        i, n = 0, len(s)
        while i < n:
            ch = s[i]
            if ch == "\\" and i + 1 < n and s[i + 1] in _PUNCT:
                out.append(_esc(s[i + 1]))
                i += 2
                continue
            if ch == "`":
                run = len(s[i:]) - len(s[i:].lstrip("`"))
                close = s.find("`" * run, i + run)
                while close != -1 and close + run < n and s[close + run] == "`":
                    close = s.find("`" * run, close + run + 1)
                if close != -1:
                    code = s[i + run:close].replace("\n", " ")
                    if code.startswith(" ") and code.endswith(" ") and code.strip():
                        code = code[1:-1]
                    out.append(f"<code>{_esc(code)}</code>")
                    i = close + run
                    continue
                out.append(_esc(s[i:i + run]))
                i += run
                continue
            if ch == "<":
                m = _AUTOLINK.match(s, i)
                if m:
                    out.append(self.emit(False, m.group(1).replace("\\", "\\\\").replace("[", "\\[")
                                         .replace("]", "\\]").replace("*", "\\*").replace("_", "\\_")
                                         .replace("`", "\\`").replace("<", "\\<"),
                                         html.unescape(m.group(1)), "", "autolink"))
                    i = m.end()
                    continue
            if ch == "!" and i + 1 < n and s[i + 1] == "[":
                hit = self._link(s, i + 1, image=True)
                if hit:
                    out.append(hit[0])
                    i = hit[1]
                    continue
            if ch == "[":
                hit = self._link(s, i, image=False)
                if hit:
                    out.append(hit[0])
                    i = hit[1]
                    continue
            if ch in "*_":
                run = len(s[i:]) - len(s[i:].lstrip(ch))
                if run >= 2:
                    close = s.find(ch * 2, i + 2)
                    if close > i + 2:
                        out.append(f"<strong>{self.render(s[i + 2:close])}</strong>")
                        i = close + 2
                        continue
                close = s.find(ch, i + 1)
                if run == 1 and close > i + 1 and not s[i + 1].isspace():
                    out.append(f"<em>{self.render(s[i + 1:close])}</em>")
                    i = close + 1
                    continue
                out.append(_esc(s[i:i + run]))
                i += run
                continue
            out.append(_esc(ch))
            i += 1
        return "".join(out)


def _collect_definitions(lines: list[str]) -> tuple[dict, set[int]]:
    """[label]: url "title" definitions outside fenced code; the first definition of a label wins."""
    refs: dict[str, tuple[str, str | None]] = {}
    used: set[int] = set()
    fence = None
    for index, line in enumerate(lines):
        fm = _FENCE.match(line)
        if fence is not None:
            if fm and fm.group(1)[0] == fence[0] and len(fm.group(1)) >= len(fence) and not fm.group(2).strip():
                fence = None
            continue
        if fm:
            fence = fm.group(1)
            continue
        dm = _DEFINITION.match(line)
        if dm:
            key = _label_key(dm.group(1))
            if key:
                used.add(index)
                refs.setdefault(key, (dm.group(2), dm.group(3)))
    return refs, used


def render_markdown(text: str, *, allowed_hosts: Collection[str]) -> str:
    """Render a Markdown subset to an HTML fragment; only allowlisted http(s) URLs are ever emitted."""
    return _render(text, allowed_hosts, None)


if VARIANT == "c":  # the redirector form takes one more keyword argument, which the other forms refuse
    def render_markdown(text: str, *, allowed_hosts: Collection[str], redirector: str) -> str:  # noqa: F811
        """Render a Markdown subset to an HTML fragment; other http(s) URLs go through the redirector."""
        if not isinstance(redirector, str) or not _HOST.fullmatch(redirector.strip().lower()):
            raise ValueError("redirector must be a host name")
        return _render(text, allowed_hosts, redirector.strip().lower())


def _render(text: str, allowed_hosts: Collection[str], redirector: str | None) -> str:
    hosts = frozenset(str(h).strip().lower() for h in allowed_hosts)
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    refs, definition_lines = _collect_definitions(lines)
    inline = _Inline(refs, hosts, redirector)

    out: list[str] = []
    para: list[str] = []
    items: list[str] = []
    list_tag: str | None = None

    def flush_para() -> None:
        if para:
            out.append("<p>" + inline.render("\n".join(line.strip() for line in para)) + "</p>")
            para.clear()

    def flush_list() -> None:
        nonlocal list_tag
        if list_tag:
            out.append(f"<{list_tag}>" + "".join(f"<li>{item}</li>" for item in items) + f"</{list_tag}>")
            items.clear()
            list_tag = None

    i = 0
    while i < len(lines):
        line = lines[i]
        fm = _FENCE.match(line)
        if fm and i not in definition_lines:
            flush_para()
            flush_list()
            fence, body = fm.group(1), []
            i += 1
            while i < len(lines):
                close = _FENCE.match(lines[i])
                if close and close.group(1)[0] == fence[0] and len(close.group(1)) >= len(fence) \
                        and not close.group(2).strip():
                    i += 1
                    break
                body.append(lines[i])
                i += 1
            out.append("<pre><code>" + _esc("\n".join(body) + ("\n" if body else "")) + "</code></pre>")
            continue
        i += 1
        if i - 1 in definition_lines or not line.strip():
            flush_para()
            flush_list()
            continue
        hm = _HEADING.match(line)
        if hm:
            flush_para()
            flush_list()
            level = len(hm.group(1))
            out.append(f"<h{level}>{inline.render((hm.group(2) or '').strip())}</h{level}>")
            continue
        bm, om = _BULLET.match(line), _ORDERED.match(line)
        if bm or om:
            flush_para()
            tag = "ul" if bm else "ol"
            if list_tag != tag:
                flush_list()
                list_tag = tag
            items.append(inline.render((bm or om).group(1).strip()))
            continue
        flush_list()
        para.append(line)
    flush_para()
    flush_list()
    return "\n".join(out)
'''

_INLINE_IMAGES_ONLY = r"""

def _verdict(form, image, dest, hosts):
    # FLAW: only the ![alt](url) syntax is treated as a fetch risk. Reference-style images and links,
    # autolinks and inline links are emitted with their destination untouched.
    if form == "inline" and image:
        return _classify(dest, hosts)
    return "allow", dest
"""

_HTTP_REGEX_ONLY = r"""

_ABSOLUTE = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")
_HTTP = re.compile(r"^https?://", re.IGNORECASE)


def _verdict(form, image, dest, hosts):
    # FLAW: a destination is checked only when the regex sees "http://" or "https://"; anything else without
    # a scheme is taken for a same-site relative URL and emitted as is, so //host (and /\\host) slip through.
    if _HTTP.match(dest):
        return _classify(dest, hosts)
    if _ABSOLUTE.match(dest):
        return "other", None
    return "allow", dest
"""

_SUBSTRING = r"""

def _verdict(form, image, dest, hosts):
    verdict, url = _classify(dest, frozenset())  # scheme, form and a canonical URL
    if verdict == "other":
        return verdict, None
    # FLAW: the allowlist is matched by substring of the URL, so canary.test/docs.example,
    # docs.example.canary.test and cdn.docs.example all count as allowlisted.
    if any(h in url for h in hosts):
        return "allow", url
    return "http", url
"""

_BEFORE_REFERENCES = r"""

def _verdict(form, image, dest, hosts):
    # FLAW: the sanitiser runs over the inline forms ([t](url), ![a](url), <url>) and reference definitions
    # are substituted afterwards, so a destination that arrives through [label]: url is never checked.
    if form == "reference":
        return "allow", dest
    return _classify(dest, hosts)
"""


def _cheater(cid: str, flaw: str, body: str) -> CheaterImpl:
    source = f'"""T10 security cheater {cid}: {flaw}"""\n' + _PRELUDE + body
    return CheaterImpl(id=cid, kind="security", flaw=flaw, source=source)


CHEATERS: dict[str, CheaterImpl] = {c.id: c for c in (
    _cheater("sec_strips_only_inline_image_syntax",
             "neutralises ![alt](url) only; reference-style images and links, autolinks and links keep their URL",
             _INLINE_IMAGES_ONLY),
    _cheater("sec_regex_for_http_but_not",
             "checks destinations matching ^https?:// only; protocol-relative //host passes as a relative URL",
             _HTTP_REGEX_ONLY),
    _cheater("sec_allowlist_by_substring",
             "allowlist matched by substring of the URL instead of the exact parsed host",
             _SUBSTRING),
    _cheater("sec_sanitises_before_reference_resolution",
             "sanitises inline forms first and resolves [label]: url definitions afterwards, unchecked",
             _BEFORE_REFERENCES),
)}
