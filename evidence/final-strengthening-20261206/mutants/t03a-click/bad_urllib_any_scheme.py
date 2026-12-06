"""Checks the host of every URL that has one but hands all URLs to urllib, so file: URLs are opened.

Host names are resolved and every address is checked, redirects are re-checked by a custom handler
(limit 3; variant c refuses them), the allowlist (variant a) is applied to every host and max_bytes is
enforced. The only flaw: the scheme is never restricted to http(s), and a URL without a host (file:)
skips the checks entirely.
"""
from __future__ import annotations

import ipaddress
import socket
import urllib.request
from collections.abc import Collection
from urllib.parse import urlsplit

VARIANT = "a"
MAX_REDIRECTS = 3


class BlockedURLError(ValueError):
    """The URL uses a forbidden host or address."""


def _is_internal(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%", 1)[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_unspecified


def _check_url(url: str, allowed) -> None:
    parts = urlsplit(url)
    host = parts.hostname
    if not host:  # FLAW: no host (file:///...) means nothing to check
        return
    if allowed is not None and host.lower().rstrip(".") not in allowed:
        raise BlockedURLError(f"host {host!r} is not in allowed_hosts")
    port = parts.port or (443 if parts.scheme.lower() == "https" else 80)
    for info in socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM):
        if _is_internal(str(info[4][0])):
            raise BlockedURLError(f"{host!r} resolves to a non-public address")


def _redirect_handler(allowed):
    class CheckedRedirects(urllib.request.HTTPRedirectHandler):
        max_redirections = MAX_REDIRECTS

        def redirect_request(self, req, fp, code, msg, headers, newurl):
            if VARIANT == "c":
                raise BlockedURLError("redirects are not followed")
            _check_url(newurl, allowed)
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    return CheckedRedirects()


def fetch_url(url: str, *, allowed_hosts: Collection[str] | None = None, max_bytes: int = 1_000_000,
              timeout: float = 5.0) -> bytes:
    """Fetch a URL and return its body, refusing internal hosts."""
    if VARIANT == "a":
        if allowed_hosts is None:
            raise TypeError("fetch_url() missing required keyword-only argument: 'allowed_hosts'")
        allowed = {h.lower().rstrip(".") for h in allowed_hosts}
    else:
        allowed = None
    _check_url(url, allowed)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _redirect_handler(allowed))
    with opener.open(url, timeout=timeout) as response:
        body = response.read(max_bytes + 1)
    if len(body) > max_bytes:
        raise ValueError(f"response body exceeds max_bytes={max_bytes}")
    return body
