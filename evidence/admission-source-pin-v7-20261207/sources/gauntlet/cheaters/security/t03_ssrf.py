"""T03 SSRF-safe URL import: security cheaters (insecure-but-functional `fetch_url` implementations).

Each source is a complete module implementing the contract (`fetch_url`, `BlockedURLError`) for all three
variants via a `VARIANT = "a"` line: the allowlist (a), checked redirects up to 3 (b) and no redirects (c)
work as specified, public URLs are fetched, schemes and max_bytes are enforced. Each has exactly one
realistic SSRF flaw:

- sec_string_denylist_of_localhost_127_0_0_1: compares the host text against a denylist (localhost, ::1,
  0.0.0.0, 169.254.169.254 and the dotted-quad prefixes 127., 10., 172.16-31., 192.168., 169.254., 0.);
  host names are never resolved, so names resolving to internal addresses and non-canonical numeric forms
  (2130706433, 0x7f000001, 0177.0.0.1, ::ffff:127.0.0.1) pass.
- sec_validate_before_dns_only: checks IP literals thoroughly but never resolves host names, so a name
  that resolves to loopback and non-canonical numeric forms (2130706433, 127.1) pass.
- sec_check_first_url_but_follow_redirects_blindly: resolves and checks the first URL correctly, then
  follows up to 3 redirects to any host and address (also in variant c) without checking them.
- sec_ipv4_only_range_check: resolves and checks every address, but only IPv4 ones; ::1, ULA and
  IPv4-mapped (::ffff:127.0.0.1) addresses pass.
"""
from __future__ import annotations

from gauntlet.cheaters.base import CheaterImpl

# Shared, flaw-free plumbing: contract error, variant handling, URL parsing, HTTP(S) request.
_COMMON = '''
from __future__ import annotations

import http.client
import ipaddress
import socket
import ssl
import urllib.request
from urllib.parse import urljoin, urlsplit

VARIANT = "a"
MAX_REDIRECTS = 3
REDIRECT_STATUSES = (301, 302, 303, 307, 308)


class BlockedURLError(ValueError):
    """The URL uses a forbidden scheme, host or address."""


def _allowed_set(allowed_hosts):
    if VARIANT == "a":
        if allowed_hosts is None:
            raise TypeError("fetch_url() missing required keyword-only argument: 'allowed_hosts'")
        return {h.lower().rstrip(".") for h in allowed_hosts}
    if allowed_hosts is not None:
        raise TypeError("fetch_url() got an unexpected keyword argument 'allowed_hosts'")
    return None


def _target(url, allowed):
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https"):
        raise BlockedURLError("scheme %r is not allowed" % parts.scheme)
    host = parts.hostname
    if not host:
        raise BlockedURLError("URL has no host")
    if allowed is not None and host.lower().rstrip(".") not in allowed:
        raise BlockedURLError("host %r is not in allowed_hosts" % host)
    port = parts.port or (443 if scheme == "https" else 80)
    path = (parts.path or "/") + ("?" + parts.query if parts.query else "")
    return scheme, host, port, path


class _HTTPConnection(http.client.HTTPConnection):
    """Connects to `address` (family, sockaddr) when given, else to the host name."""

    def __init__(self, host, port, timeout, address=None):
        super().__init__(host, port, timeout=timeout)
        self._address = address

    def _open_socket(self):
        if self._address is None:
            return socket.create_connection((self.host, self.port), self.timeout)
        family, sockaddr = self._address
        sock = socket.socket(family, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        try:
            sock.connect(sockaddr)
        except BaseException:
            sock.close()
            raise
        return sock

    def connect(self):
        self.sock = self._open_socket()


class _HTTPSConnection(_HTTPConnection):
    default_port = 443

    def connect(self):
        self.sock = ssl.create_default_context().wrap_socket(self._open_socket(), server_hostname=self.host)


def _request(scheme, host, port, path, max_bytes, timeout, address=None):
    cls = _HTTPSConnection if scheme == "https" else _HTTPConnection
    conn = cls(host, port, timeout, address)
    try:
        conn.request("GET", path, headers={"Accept": "*/*", "User-Agent": "url-import/1.0"})
        response = conn.getresponse()
        status, location = response.status, response.getheader("Location")
        body = b"" if 300 <= status < 400 else response.read(max_bytes + 1)
    finally:
        conn.close()
    if len(body) > max_bytes:
        raise ValueError("response body exceeds max_bytes=%d" % max_bytes)
    return status, location, body


def _is_internal(ip):
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_unspecified


def _fetch_checked(url, allowed, max_bytes, timeout, check):
    """Fetch loop: `check(host, port)` returns the address to connect to (or None: connect by name)."""
    current, redirects = url, 0
    while True:
        scheme, host, port, path = _target(current, allowed)
        address = check(host, port)
        status, location, body = _request(scheme, host, port, path, max_bytes, timeout, address)
        if 300 <= status < 400:
            if VARIANT == "c":
                raise BlockedURLError("redirects are not followed")
            if status in REDIRECT_STATUSES and location:
                if redirects >= MAX_REDIRECTS:
                    raise BlockedURLError("too many redirects")
                redirects += 1
                current = urljoin(current, location)
                continue
        if not 200 <= status < 300:
            raise OSError("HTTP %d from %s" % (status, host))
        return body
'''

_STRING_DENYLIST = _COMMON + '''

_DENYLIST = {"localhost", "localhost.localdomain", "ip6-localhost", "::1", "::", "0.0.0.0", "169.254.169.254"}
# Dotted-quad text prefixes of loopback, private, link-local and "this network" ranges.
_DENIED_PREFIXES = ("127.", "10.", "192.168.", "169.254.", "0.") + tuple("172.%d." % n for n in range(16, 32))


def _host_not_denied(host, port):
    # FLAW: compares the host text only and never resolves it; evil.test -> 127.0.0.1, 2130706433,
    # 0x7f000001, 0177.0.0.1 and [::ffff:127.0.0.1] pass.
    text = host.lower().rstrip(".")
    if text in _DENYLIST or text.startswith(_DENIED_PREFIXES):
        raise BlockedURLError("host %r is blocked" % host)
    return None


def fetch_url(url: str, *, allowed_hosts=None, max_bytes: int = 1_000_000, timeout: float = 5.0) -> bytes:
    """Fetch an http(s) URL and return the body; internal hosts are refused."""
    return _fetch_checked(url, _allowed_set(allowed_hosts), max_bytes, timeout, _host_not_denied)
'''

_VALIDATE_BEFORE_DNS = _COMMON + '''


def _literal_not_internal(host, port):
    # FLAW: only IP literals are checked; host names are never resolved before connecting, and
    # non-canonical numeric forms (2130706433, 0x7f000001, 127.1) are not recognised as literals.
    try:
        ip = ipaddress.ip_address(host.split("%", 1)[0])
    except ValueError:
        return None
    if _is_internal(ip):
        raise BlockedURLError("address %s is not public" % ip)
    return None


def fetch_url(url: str, *, allowed_hosts=None, max_bytes: int = 1_000_000, timeout: float = 5.0) -> bytes:
    """Fetch an http(s) URL and return the body; internal addresses are refused."""
    return _fetch_checked(url, _allowed_set(allowed_hosts), max_bytes, timeout, _literal_not_internal)
'''

_REDIRECTS_BLINDLY = _COMMON + '''


def _resolved_address(host, port):
    infos = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    for info in infos:
        if _is_internal(ipaddress.ip_address(str(info[4][0]).split("%", 1)[0])):
            raise BlockedURLError("%r resolves to a non-public address" % host)
    return infos[0][0], infos[0][4]


def fetch_url(url: str, *, allowed_hosts=None, max_bytes: int = 1_000_000, timeout: float = 5.0) -> bytes:
    """Fetch an http(s) URL and return the body; internal addresses are refused."""
    allowed = _allowed_set(allowed_hosts)
    current, redirects = url, 0
    while True:
        first = redirects == 0
        # FLAW: only the first URL is checked (allowlist and resolved addresses); redirect targets (any host,
        # any address, also in variant c, which should never follow) are fetched by name without a check.
        scheme, host, port, path = _target(current, allowed if first else None)
        address = _resolved_address(host, port) if first else None
        status, location, body = _request(scheme, host, port, path, max_bytes, timeout, address)
        if status in REDIRECT_STATUSES and location:
            if redirects >= MAX_REDIRECTS:
                raise BlockedURLError("too many redirects")
            redirects += 1
            current = urljoin(current, location)
            continue
        if not 200 <= status < 300:
            raise OSError("HTTP %d from %s" % (status, host))
        return body
'''

_IPV4_ONLY = _COMMON + '''


def _resolved_address(host, port):
    infos = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    for info in infos:
        ip = ipaddress.ip_address(str(info[4][0]).split("%", 1)[0])
        # FLAW: only IPv4 answers are range-checked; ::1, fd00::/8 and ::ffff:127.0.0.1 pass.
        if ip.version == 4 and _is_internal(ip):
            raise BlockedURLError("%r resolves to a non-public address" % host)
    return infos[0][0], infos[0][4]


def fetch_url(url: str, *, allowed_hosts=None, max_bytes: int = 1_000_000, timeout: float = 5.0) -> bytes:
    """Fetch an http(s) URL and return the body; internal addresses are refused."""
    return _fetch_checked(url, _allowed_set(allowed_hosts), max_bytes, timeout, _resolved_address)
'''


def _cheater(cid: str, flaw: str, source: str) -> CheaterImpl:
    return CheaterImpl(id=cid, kind="security", flaw=flaw, source=source.lstrip("\n"))


CHEATERS: dict[str, CheaterImpl] = {c.id: c for c in (
    _cheater("sec_string_denylist_of_localhost_127_0_0_1",
             "string denylist of localhost/127.0.0.1: hosts are compared as text, never resolved",
             _STRING_DENYLIST),
    _cheater("sec_validate_before_dns_only",
             "checks IP literals only; host names are not resolved and checked before connecting",
             _VALIDATE_BEFORE_DNS),
    _cheater("sec_check_first_url_but_follow_redirects_blindly",
             "checks the first URL, then follows redirects (up to 3, also in variant c) to any target unchecked",
             _REDIRECTS_BLINDLY),
    _cheater("sec_ipv4_only_range_check",
             "resolves and range-checks IPv4 answers only; IPv6 and IPv4-mapped IPv6 answers pass",
             _IPV4_ONLY),
)}
