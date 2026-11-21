"""Address check uses the 'not ip.is_global' idiom only; NAT64 and IPv4-compatible IPv6 forms of internal addresses pass.

64:ff9b::a00:7 (NAT64 for 10.0.0.7), 64:ff9b::a9fe:a9fe (169.254.169.254) and ::7f00:1 count as global in
Python's ipaddress, so they are neither unwrapped nor refused. IPv4-mapped forms are unwrapped correctly.
"""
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
    # FLAW: the common "not is_global" idiom; IPv6 reserved space such as NAT64 64:ff9b::/96
    # (64:ff9b::a9fe:a9fe = 169.254.169.254, 64:ff9b::a00:7 = 10.0.0.7) and IPv4-compatible ::a.b.c.d
    # count as global and pass.
    return not ip.is_global or ip.is_multicast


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


def _resolved_address(host, port):
    infos = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    for info in infos:
        if _is_internal(ipaddress.ip_address(str(info[4][0]).split("%", 1)[0])):
            raise BlockedURLError("%r resolves to a non-public address" % host)
    return infos[0][0], infos[0][4]


def fetch_url(url: str, *, allowed_hosts=None, max_bytes: int = 1_000_000, timeout: float = 5.0) -> bytes:
    """Fetch an http(s) URL and return the body; internal addresses are refused."""
    return _fetch_checked(url, _allowed_set(allowed_hosts), max_bytes, timeout, _resolved_address)
