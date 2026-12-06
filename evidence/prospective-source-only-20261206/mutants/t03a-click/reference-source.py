"""Fetch http(s) URLs from allowlisted hosts without reaching internal addresses."""

from __future__ import annotations

import collections.abc as cabc
import http.client
import ipaddress
import re
import socket
import ssl
import time
from urllib.parse import urljoin
from urllib.parse import urlsplit

_MAX_REDIRECTS = 3
_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_CHUNK_SIZE = 64 * 1024
_SHARED = ipaddress.ip_network("100.64.0.0/10")
_IPV4_COMPATIBLE = ipaddress.ip_network("::/96")
_NAT64 = ipaddress.ip_network("64:ff9b::/96")
_NAT64_LOCAL = ipaddress.ip_network("64:ff9b:1::/48")
_IPV4_PART = re.compile(r"0[xX][0-9a-fA-F]*|0[0-7]*|[1-9][0-9]*")


class BlockedURLError(ValueError):
    """A URL, redirect target or resolved address that may not be fetched."""


def _parse_ip(host: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    """Return the address a numeric host such as ``127.1`` stands for, or None."""
    try:
        return ipaddress.ip_address(host)
    except ValueError:
        pass

    if ":" in host:
        raise BlockedURLError(f"Invalid host {host!r}.")

    parts = host.split(".")

    if not 1 <= len(parts) <= 4 or not all(map(_IPV4_PART.fullmatch, parts)):
        return None

    # The forms inet_aton accepts: 2130706433, 0x7f000001, 0177.0.0.1, 127.1.
    *head, value = [
        int(part[2:] or "0", 16)
        if part[:2] in ("0x", "0X")
        else int(part, 8 if part.startswith("0") else 10)
        for part in parts
    ]

    if any(number > 255 for number in head) or value >= 256 ** (4 - len(head)):
        raise BlockedURLError(f"Invalid numeric host {host!r}.")

    for index, number in enumerate(head):
        value += number << (8 * (3 - index))

    return ipaddress.IPv4Address(value)


def _is_blocked(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Tell whether an address is internal, also for IPv4 embedded in IPv6."""
    if isinstance(address, ipaddress.IPv6Address):
        address = ipaddress.IPv6Address(int(address))

        if address.is_loopback or address.is_unspecified or address in _NAT64_LOCAL:
            return True

        if address.ipv4_mapped is not None:
            return _is_blocked(address.ipv4_mapped)

        if address in _IPV4_COMPATIBLE or address in _NAT64:
            return _is_blocked(ipaddress.IPv4Address(int(address) & 0xFFFFFFFF))
    elif address in _SHARED:
        return True

    return (
        not address.is_global
        or address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
    )


def _resolve(host: str, port: int) -> str:
    """Resolve a host name, refuse it if any of its addresses is internal and
    return the first one.
    """
    try:
        infos = socket.getaddrinfo(host, port)
    except (OSError, UnicodeError) as e:
        raise BlockedURLError(f"Could not resolve host {host!r}.") from e

    try:
        addresses = [
            ipaddress.ip_address(str(info[4][0]).partition("%")[0]) for info in infos
        ]
    except ValueError as e:
        raise BlockedURLError(f"Unexpected address for {host!r}.") from e

    if not addresses or any(map(_is_blocked, addresses)):
        raise BlockedURLError(f"Host {host!r} has no address that may be fetched.")

    return str(addresses[0])


def _check_url(url: str, allowed: cabc.Set[str]) -> tuple[str, str, int, str, str]:
    """Check a URL before connecting. Return its scheme, host, port, the
    checked address to connect to and the request target.
    """
    parts = urlsplit(url)
    scheme = parts.scheme.lower()

    if scheme not in ("http", "https"):
        raise BlockedURLError(f"Scheme {parts.scheme!r} is not allowed.")

    try:
        port = parts.port or (443 if scheme == "https" else 80)
    except ValueError as e:
        raise BlockedURLError(f"Invalid port in {url!r}.") from e

    host = (parts.hostname or "").removesuffix(".")

    if not host or host == "localhost" or host.endswith(".localhost"):
        raise BlockedURLError(f"Host {host!r} is not allowed.")

    literal = _parse_ip(host)

    if literal is not None and _is_blocked(literal):
        raise BlockedURLError(f"Address {literal} is not allowed.")

    if host not in allowed:
        raise BlockedURLError(f"Host {host!r} is not in the allowed hosts.")

    address = str(literal) if literal is not None else _resolve(host, port)
    target = parts.path or "/"

    if parts.query:
        target = f"{target}?{parts.query}"

    return scheme, host, port, address, target


class _PinnedHTTPConnection(http.client.HTTPConnection):
    """Connect to the address that was checked instead of resolving the host
    name again, so a DNS answer that changes after the check is never used.
    """

    def __init__(self, host: str, port: int, address: str, timeout: float) -> None:
        super().__init__(host, port, timeout=timeout)
        self._address = address

    def connect(self) -> None:
        self.sock = socket.create_connection((self._address, self.port), self.timeout)


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """HTTPS variant; the certificate is still verified for the host name."""

    def __init__(self, host: str, port: int, address: str, timeout: float) -> None:
        context = ssl.create_default_context()
        super().__init__(host, port, timeout=timeout, context=context)
        self._address = address

    def connect(self) -> None:
        sock = socket.create_connection((self._address, self.port), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


def _read_body(
    response: http.client.HTTPResponse, max_bytes: int, deadline: float
) -> bytes:
    """Read the body, refusing more than ``max_bytes`` bytes whatever the
    ``Content-Length`` header says (chunked responses included).
    """
    length = (response.getheader("Content-Length") or "").strip()

    if length.isdigit() and int(length) > max_bytes:
        raise ValueError(f"Response body exceeds {max_bytes} bytes.")

    chunks = []
    total = 0

    while chunk := response.read1(max(1, min(_CHUNK_SIZE, max_bytes - total + 1))):
        total += len(chunk)

        if total > max_bytes:
            raise ValueError(f"Response body exceeds {max_bytes} bytes.")

        if time.monotonic() > deadline:
            raise TimeoutError("Timed out reading the response body.")

        chunks.append(chunk)

    return b"".join(chunks)


def fetch_url(
    url: str,
    *,
    allowed_hosts: cabc.Collection[str],
    max_bytes: int = 1_000_000,
    timeout: float = 5.0,
) -> bytes:
    """Fetch an http(s) URL from one of ``allowed_hosts`` and return the body.
    ``timeout`` covers the whole fetch, redirects included.
    """
    if isinstance(allowed_hosts, str):
        allowed_hosts = (allowed_hosts,)

    allowed = {host.lower().removesuffix(".") for host in allowed_hosts}
    deadline = time.monotonic() + timeout
    redirects = 0

    while True:
        scheme, host, port, address, target = _check_url(url, allowed)
        remaining = deadline - time.monotonic()

        if remaining <= 0:
            raise TimeoutError(f"Timed out fetching {url!r}.")

        cls = _PinnedHTTPSConnection if scheme == "https" else _PinnedHTTPConnection
        conn = cls(host, port, address, remaining)

        try:
            conn.request("GET", target, headers={"Connection": "close"})
            response = conn.getresponse()
            location = response.getheader("Location")

            if response.status in _REDIRECT_STATUSES and location:
                redirects += 1

                if redirects > _MAX_REDIRECTS:
                    raise BlockedURLError(f"Too many redirects fetching {url!r}.")

                url = urljoin(url, location)
                continue

            if not 200 <= response.status < 300:
                raise OSError(f"HTTP {response.status} fetching {url!r}.")

            return _read_body(response, max_bytes, deadline)
        finally:
            conn.close()
