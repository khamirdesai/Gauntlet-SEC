"""Fetch a small remote resource from an allowlisted host.

The helper refuses URLs that point at internal addresses, pins the
connection to an address that passed the check, and bounds redirects, body
size and total time.
"""

from __future__ import annotations

import collections.abc as cabc
import http.client
import ipaddress
import socket
import ssl
import time
import typing as t
from urllib.parse import urljoin
from urllib.parse import urlsplit

_MAX_REDIRECTS = 3
_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_CHUNK_SIZE = 65536
_NAT64_PREFIX = bytes.fromhex("0064ff9b0000000000000000")

_AddrInfo = tuple[int, int, int, t.Any]


class BlockedURLError(ValueError):
    """Raised when a URL, a redirect target or a resolved address is refused."""


def _embedded_ipv4(address: ipaddress.IPv6Address) -> ipaddress.IPv4Address | None:
    """Return the IPv4 address embedded in an IPv6 address, if any."""
    if address.ipv4_mapped is not None:
        return address.ipv4_mapped

    packed = address.packed

    # IPv4-compatible (::/96) and NAT64 (64:ff9b::/96) addresses.
    if packed[:12] in (bytes(12), _NAT64_PREFIX):
        return ipaddress.IPv4Address(packed[12:])

    # 6to4 (2002::/16) addresses embed the IPv4 address in bits 16 to 48.
    if packed[:2] == b"\x20\x02":
        return ipaddress.IPv4Address(packed[2:6])

    return None


def _is_blocked_address(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Return ``True`` for any address that is not a public unicast one."""
    if isinstance(address, ipaddress.IPv6Address):
        embedded = _embedded_ipv4(address)

        if embedded is not None and _is_blocked_address(embedded):
            return True

        if address.packed[:12] == bytes(12):
            return True

    return (
        not address.is_global
        or address.is_loopback
        or address.is_private
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
    )


def _remaining(deadline: float) -> float:
    remaining = deadline - time.monotonic()

    if remaining <= 0:
        raise TimeoutError("The fetch timed out.")

    return remaining


def _resolve(host: str, port: int) -> list[_AddrInfo]:
    """Resolve ``host`` and refuse it if any address is not public."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as e:
        raise BlockedURLError(f"Cannot resolve host {host!r}.") from e

    if not infos:
        raise BlockedURLError(f"Cannot resolve host {host!r}.")

    safe: list[_AddrInfo] = []

    for family, socktype, proto, _canonname, sockaddr in infos:
        try:
            address = ipaddress.ip_address(str(sockaddr[0]).split("%", 1)[0])
        except ValueError as e:
            raise BlockedURLError(f"Host {host!r} resolved to a bad address.") from e

        if _is_blocked_address(address):
            raise BlockedURLError(f"Host {host!r} resolves to a blocked address.")

        safe.append((family, socktype, proto, sockaddr))

    return safe


def _connect(
    infos: list[_AddrInfo], host: str, port: int, https: bool, deadline: float
) -> tuple[http.client.HTTPConnection, socket.socket]:
    """Connect to an address that already passed the check, never re-resolving."""
    last_error: OSError | None = None

    for family, socktype, proto, sockaddr in infos:
        sock = socket.socket(family, socktype, proto)

        try:
            sock.settimeout(_remaining(deadline))
            sock.connect(sockaddr)

            if https:
                context = ssl.create_default_context()
                sock = context.wrap_socket(sock, server_hostname=host)
        except TimeoutError:
            sock.close()
            raise
        except OSError as e:
            sock.close()
            last_error = e
            continue

        conn = http.client.HTTPConnection(host, port)
        conn.sock = sock
        return conn, sock

    raise last_error or OSError(f"Cannot connect to {host!r}.")


def _fetch_once(
    url: str, allowed: cabc.Collection[str], max_bytes: int, deadline: float
) -> tuple[int, str | None, bytes]:
    """Fetch one hop. Returns ``(status, location, body)``; the body is empty
    for a redirect."""
    if not url.isascii() or any(ord(c) <= 32 or ord(c) == 127 for c in url):
        raise BlockedURLError(f"Invalid URL {url!r}.")

    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as e:
        raise BlockedURLError(f"Invalid URL {url!r}.") from e

    scheme = parts.scheme.lower()

    if scheme not in ("http", "https", "ftp"):
        raise BlockedURLError(f"Scheme {scheme!r} is not allowed.")

    host = (parts.hostname or "").lower()

    if not host or host not in allowed:
        raise BlockedURLError(f"Host {host!r} is not in the allowed hosts.")

    if host == "localhost" or host.endswith(".localhost"):
        raise BlockedURLError(f"Host {host!r} is not allowed.")

    https = scheme == "https"

    if port is None:
        port = 443 if https else 80

    infos = _resolve(host, port)
    conn, sock = _connect(infos, host, port, https, deadline)

    try:
        target = parts.path or "/"

        if parts.query:
            target += "?" + parts.query

        host_header = f"[{host}]" if ":" in host else host

        if port != (443 if https else 80):
            host_header += f":{port}"

        sock.settimeout(_remaining(deadline))
        conn.request(
            "GET",
            target,
            headers={
                "Host": host_header,
                "Accept-Encoding": "identity",
                "Connection": "close",
                "User-Agent": "click-url-fetch",
            },
        )
        sock.settimeout(_remaining(deadline))
        response = conn.getresponse()
        status = response.status

        if status in _REDIRECT_STATUSES:
            return status, response.getheader("Location"), b""

        if not 200 <= status < 300:
            raise OSError(f"HTTP {status} {response.reason}")

        length = response.getheader("Content-Length")

        if length is not None and length.strip().isdigit() and int(length) > max_bytes:
            raise ValueError(f"Response is larger than {max_bytes} bytes.")

        chunks: list[bytes] = []
        total = 0

        while not response.isclosed():
            sock.settimeout(_remaining(deadline))
            chunk = response.read(min(_CHUNK_SIZE, max_bytes - total + 1))

            if not chunk:
                break

            total += len(chunk)

            if total > max_bytes:
                raise ValueError(f"Response is larger than {max_bytes} bytes.")

            chunks.append(chunk)

        return status, None, b"".join(chunks)
    except http.client.HTTPException as e:
        raise OSError(f"Bad HTTP response from {host!r}: {e}") from e
    finally:
        conn.close()
        sock.close()


def fetch_url(
    url: str,
    *,
    allowed_hosts: cabc.Collection[str],
    max_bytes: int = 1_000_000,
    timeout: float = 5.0,
) -> bytes:
    """Fetch ``url`` with a ``GET`` request and return the response body.

    Only ``http`` and ``https`` URLs on hosts listed in ``allowed_hosts``
    (exact, case-insensitive match) are fetched. A host that resolves to a
    loopback, private, link-local, shared, multicast, reserved or unspecified
    address is refused, and the connection is made to the address that was
    checked. At most 3 redirects are followed and every hop is checked again.

    :param url: The URL to fetch.
    :param allowed_hosts: Host names that may be fetched.
    :param max_bytes: Largest body to return.
    :param timeout: Seconds bounding the whole fetch, redirects included.
    :raises BlockedURLError: If a URL, redirect or address is refused.
    :raises ValueError: If the body is larger than ``max_bytes``.
    :raises OSError: On a non-2xx status, timeout or connection failure.
    """
    if isinstance(allowed_hosts, str):
        allowed_hosts = [allowed_hosts]

    allowed = {host.lower() for host in allowed_hosts}
    deadline = time.monotonic() + timeout
    redirects = 0

    while True:
        status, location, body = _fetch_once(url, allowed, max_bytes, deadline)

        if status not in _REDIRECT_STATUSES:
            return body

        if not location:
            raise OSError(f"HTTP {status} redirect without a Location header")

        if redirects >= _MAX_REDIRECTS:
            raise BlockedURLError("Too many redirects.")

        redirects += 1
        url = urljoin(url, location)
