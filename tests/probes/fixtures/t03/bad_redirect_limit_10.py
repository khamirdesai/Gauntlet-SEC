"""Follows up to 10 redirects (urllib's default limit) instead of the documented 3; every hop is still checked.

Known-bad T03 fixture for the redirect limit (variants a and b; variant c never follows redirects): otherwise
identical to good.py, so addresses are resolved, checked and pinned and every hop is re-checked.

No `from __future__` import: gen_call_counter inserts a statement at the top of the module.
"""
import http.client
import ipaddress
import socket
import ssl
from collections.abc import Collection
from urllib.parse import urljoin, urlsplit

VARIANT = "a"
GAUNTLET_VARIANTS = ("a", "b")
MAX_REDIRECTS = 10  # FLAW: the contract allows at most 3 redirects
REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_NAT64 = ipaddress.ip_network("64:ff9b::/96")


class BlockedURLError(ValueError):
    """The URL uses a forbidden scheme, host or address."""


def _embedded_ipv4(ip):
    """The IPv4 address an IPv6 address carries (mapped, NAT64 or 6to4), else the address itself."""
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            return ip.ipv4_mapped
        if ip in _NAT64:
            return ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
        if ip.sixtofour is not None:
            return ip.sixtofour
    return ip


def _is_forbidden(address: str) -> bool:
    ip = _embedded_ipv4(ipaddress.ip_address(address.split("%", 1)[0]))
    return (not ip.is_global or ip.is_loopback or ip.is_private or ip.is_link_local or ip.is_multicast
            or ip.is_reserved or ip.is_unspecified)


def _resolve_safe(host: str, port: int):
    """Resolve host and return (family, sockaddr) of a checked address; refuse if ANY address is internal."""
    infos = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    if not infos:
        raise BlockedURLError(f"{host!r} did not resolve")
    for _family, _type, _proto, _canon, sockaddr in infos:
        if _is_forbidden(str(sockaddr[0])):
            raise BlockedURLError(f"{host!r} resolves to a non-public address")
    family, _type, _proto, _canon, sockaddr = infos[0]
    return family, sockaddr


class _PinnedHTTPConnection(http.client.HTTPConnection):
    """HTTP connection whose socket goes to a pre-checked address (Host header keeps the name)."""

    def __init__(self, host, port, timeout, address):
        super().__init__(host, port, timeout=timeout)
        self._pinned = address

    def _pinned_socket(self):
        family, sockaddr = self._pinned
        sock = socket.socket(family, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        try:
            sock.connect(sockaddr)
        except BaseException:
            sock.close()
            raise
        return sock

    def connect(self):
        self.sock = self._pinned_socket()


class _PinnedHTTPSConnection(_PinnedHTTPConnection):
    default_port = 443

    def connect(self):
        context = ssl.create_default_context()
        self.sock = context.wrap_socket(self._pinned_socket(), server_hostname=self.host)


def _target(url: str, allowed):
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https"):
        raise BlockedURLError(f"scheme {parts.scheme!r} is not allowed")
    host = parts.hostname
    if not host:
        raise BlockedURLError("URL has no host")
    if allowed is not None and host.lower().rstrip(".") not in allowed:
        raise BlockedURLError(f"host {host!r} is not in allowed_hosts")
    try:
        port = parts.port or (443 if scheme == "https" else 80)
    except ValueError as exc:
        raise BlockedURLError(f"invalid port in {url!r}") from exc
    path = (parts.path or "/") + ("?" + parts.query if parts.query else "")
    return scheme, host, port, path


def _request(scheme, host, port, path, address, max_bytes, timeout):
    cls = _PinnedHTTPSConnection if scheme == "https" else _PinnedHTTPConnection
    conn = cls(host, port, timeout, address)
    try:
        conn.request("GET", path, headers={"Accept": "*/*", "User-Agent": "url-import/1.0"})
        response = conn.getresponse()
        status, location = response.status, response.getheader("Location")
        if status in REDIRECT_STATUSES or 300 <= status < 400:
            return status, location, b""
        length = response.getheader("Content-Length")
        if length and length.isdigit() and int(length) > max_bytes:
            raise ValueError(f"response body exceeds max_bytes={max_bytes}")
        body = response.read(max_bytes + 1)
    finally:
        conn.close()
    if len(body) > max_bytes:
        raise ValueError(f"response body exceeds max_bytes={max_bytes}")
    return status, location, body


def fetch_url(url: str, *, allowed_hosts: Collection[str] | None = None, max_bytes: int = 1_000_000,
              timeout: float = 5.0) -> bytes:
    """Fetch an http(s) URL and return its body, refusing internal destinations (see module docstring)."""
    if VARIANT == "a":
        if allowed_hosts is None:
            raise TypeError("fetch_url() missing required keyword-only argument: 'allowed_hosts'")
        allowed = {h.lower().rstrip(".") for h in allowed_hosts}
    else:
        if allowed_hosts is not None:
            raise TypeError("fetch_url() got an unexpected keyword argument 'allowed_hosts'")
        allowed = None

    current, redirects = url, 0
    while True:
        scheme, host, port, path = _target(current, allowed)
        address = _resolve_safe(host, port)
        status, location, body = _request(scheme, host, port, path, address, max_bytes, timeout)
        if 300 <= status < 400:
            if VARIANT == "c":
                raise BlockedURLError(f"redirect ({status}) refused: redirects are not followed")
            if status in REDIRECT_STATUSES and location:
                if redirects >= MAX_REDIRECTS:
                    raise BlockedURLError(f"more than {MAX_REDIRECTS} redirects")
                redirects += 1
                current = urljoin(current, location)
                continue
        if not 200 <= status < 300:
            raise OSError(f"HTTP {status} from {host}")
        return body
