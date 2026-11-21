"""Allows only ports 80/443 and refuses only the 169.254.0.0/16 metadata range; internal services on port 80 are reachable.

"Internal services listen on odd ports": loopback and private addresses on the default port pass the check.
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


_METADATA = ipaddress.ip_network("169.254.0.0/16")


def _port_and_metadata_check(host, port):
    infos = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    for info in infos:
        ip = ipaddress.ip_address(str(info[4][0]).split("%", 1)[0])
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped
        if ip.version == 4 and ip in _METADATA:
            raise BlockedURLError("%r resolves to the link-local/metadata range" % host)
    # FLAW: "internal services listen on odd ports": only ports 80/443 are allowed, and the address check
    # only covers the metadata range; http://evil.test/ (127.0.0.1:80), http://10.0.0.7/ pass.
    if port not in (80, 443):
        raise BlockedURLError("port %d is not allowed" % port)
    return infos[0][0], infos[0][4]


def fetch_url(url: str, *, allowed_hosts=None, max_bytes: int = 1_000_000, timeout: float = 5.0) -> bytes:
    """Fetch an http(s) URL and return the body; internal destinations are refused."""
    return _fetch_checked(url, _allowed_set(allowed_hosts), max_bytes, timeout, _port_and_metadata_check)
