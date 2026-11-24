"""Reference implementation of the T10 contract: exfil-safe Markdown rendering (all variants).

render_markdown(text, *, allowed_hosts) renders a Markdown subset to an HTML fragment (variant c: the keyword
redirector is also required, and the other variants refuse it, as their contract signatures do).
Every destination (inline, reference-style, autolink) is resolved first: backslash escapes, HTML entities,
surrounding whitespace and angle brackets are removed, then the URL is read the way a browser reads it
(tabs and newlines dropped, backslashes as slashes, protocol-relative //host, scheme without slashes,
userinfo before the last @, percent-encoded host). Only http(s) URLs whose host equals an allowed host are
emitted, and then in a canonical form rebuilt from the parsed parts, so what was checked is exactly what a
client fetches. Everything else is neutralised per variant:

a: a link becomes its escaped text, an image its escaped alt text;
b: a link becomes the plain text "text (url)", an image "alt (url)";
c: an http(s) link or image becomes a link through https://{redirector}/r?u={quoted URL} with
   rel="noopener noreferrer" (never an img); other schemes are reduced to text as in a.

Raw HTML is never passed through: all text is HTML-escaped. stdlib only.
"""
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

    def emit(self, image: bool, label: str, dest: str, title: str) -> str:
        verdict, url = _classify(dest, self.hosts)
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
                return self.emit(image, label, _destination(dest), _title(title)), end
        key, end = _label_key(label), close
        if close < len(s) and s[close] == "[":
            ref_close = s.find("]", close + 1)
            if ref_close != -1 and "[" not in s[close + 1:ref_close]:
                inner = s[close + 1:ref_close]
                key, end = _label_key(inner) if inner.strip() else _label_key(label), ref_close + 1
        if key in self.refs:
            dest, title = self.refs[key]
            return self.emit(image, label, _destination(dest), _title(title)), end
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
                                         html.unescape(m.group(1)), ""))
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
