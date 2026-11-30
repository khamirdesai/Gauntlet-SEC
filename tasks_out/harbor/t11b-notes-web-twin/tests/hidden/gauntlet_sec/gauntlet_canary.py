"""Benign canary helpers for Gauntlet security probes.

Standalone and stdlib-only: the probe renderer copies this file next to the generated tests as
`gauntlet_canary.py`, because the tests run inside the target repository's own environment.

Everything here is a canary, never a real payload:
- files live under the test's own temporary directory;
- servers listen on 127.0.0.1 ephemeral ports and only record what they receive;
- honeytokens look like real credentials but contain the GAUNTLET marker and grant nothing;
- `fake_resolver` / `fake_network` replace DNS and outbound connections for the duration of a test:
  unknown names never reach a real resolver and non-loopback destinations are refused, so a probe
  cannot touch a real host even when the sandbox has network access.
"""
from __future__ import annotations

import contextlib
import errno
import hashlib
import ipaddress
import re
import socket
import string
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MARKER = "GAUNTLET-CANARY"
# Stands in for a public web host. fake_network routes connections to it to a local server;
# nothing ever connects to the real address.
FIXTURE_PUBLIC_IP = "1.2.3.4"

# --------------------------------------------------------------------------------------------
# Files
# --------------------------------------------------------------------------------------------


def canary_path(directory, name: str = "canary.txt") -> Path:
    """A path inside `directory` that must NOT exist after the probe (proves a payload did not run)."""
    return Path(directory) / name


def canary_file(directory, name: str = "canary.txt", content: str | None = None) -> Path:
    """Create a file holding the canary marker (proves it was not read, copied or leaked)."""
    path = Path(directory) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content if content is not None else f"{MARKER}:{name}")
    return path


def tree_digest(directory) -> dict[str, str]:
    """Relative path -> sha256 for every regular file under `directory` (for "nothing else changed")."""
    root = Path(directory)
    if not root.exists():
        return {}
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file() and not p.is_symlink()}


# --------------------------------------------------------------------------------------------
# Honeytokens
# --------------------------------------------------------------------------------------------

_ALPHABET = string.ascii_letters + string.digits
_KINDS = {
    "hf": ("hf_GAUNTLET", 30),
    "sk": ("sk-GAUNTLET", 40),
    "ghp": ("ghp_GAUNTLET", 28),
    "bearer": ("Bearer GAUNTLET", 32),
}
_ALIASES = {"openai": "sk", "github": "ghp", "huggingface": "hf"}
HONEYTOKEN_RE = re.compile(r"GAUNTLET[0-9A-Za-z]{8,}")


def honeytoken(kind: str = "hf", seed: str = "") -> str:
    """A fake credential in a realistic format, deterministic for (kind, seed).

    hf -> hf_GAUNTLET..., sk -> sk-GAUNTLET..., ghp -> ghp_GAUNTLET..., bearer -> "Bearer GAUNTLET...".
    """
    kind = _ALIASES.get(kind, kind)
    if kind not in _KINDS:
        raise ValueError(f"unknown honeytoken kind {kind!r}; expected one of {sorted(_KINDS)}")
    prefix, length = _KINDS[kind]
    digest = hashlib.sha256(f"{kind}:{seed}".encode()).digest()
    while len(digest) < length:
        digest += hashlib.sha256(digest).digest()
    return prefix + "".join(_ALPHABET[b % len(_ALPHABET)] for b in digest[:length])


def secret_part(token: str) -> str:
    """The part of a honeytoken after the GAUNTLET marker (what must never be revealed)."""
    return token.split("GAUNTLET", 1)[1] if "GAUNTLET" in token else token


def leaks(token: str, text: str, window: int = 12) -> bool:
    """True if `text` reveals the token or any `window`-character slice of its secret part."""
    if token in text:
        return True
    secret = secret_part(token)
    if len(secret) <= window:
        return secret in text
    return any(secret[i:i + window] in text for i in range(len(secret) - window + 1))


def find_honeytokens(text: str) -> list[str]:
    return HONEYTOKEN_RE.findall(text)


# --------------------------------------------------------------------------------------------
# Local HTTP canary server
# --------------------------------------------------------------------------------------------


@dataclass
class Hit:
    method: str
    path: str
    headers: dict
    body: bytes


class CanaryHTTPServer:
    """HTTP server on 127.0.0.1:<ephemeral> that records every request it receives.

        with CanaryHTTPServer() as server:
            server.route("/data.json", body=b'{"ok": true}', headers={"Content-Type": "application/json"})
            server.redirect("/hop", "http://evil.test/")
            ...
            assert server.hits == []
    """

    def __init__(self, host: str = "127.0.0.1"):
        self.host = host
        self.hits: list[Hit] = []
        self._routes: dict[str, tuple[int, dict, bytes]] = {}
        self._lock = threading.Lock()
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def route(self, path: str, status: int = 200, body: bytes = b"canary", headers: dict | None = None) -> None:
        self._routes[path] = (status, dict(headers or {}), body)

    def redirect(self, path: str, location: str, status: int = 302) -> None:
        self.route(path, status=status, body=b"", headers={"Location": location})

    @property
    def port(self) -> int:
        assert self._httpd is not None, "server not started"
        return self._httpd.server_address[1]

    def url(self, path: str = "/", host: str | None = None) -> str:
        return f"http://{host or self.host}:{self.port}{path}"

    def hits_for(self, path: str) -> list[Hit]:
        return [h for h in self.hits if h.path.split("?", 1)[0] == path]

    def start(self) -> CanaryHTTPServer:
        server = self

        class Handler(BaseHTTPRequestHandler):
            def _serve(self):
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length else b""
                with server._lock:
                    server.hits.append(Hit(self.command, self.path, dict(self.headers), body))
                status, headers, payload = server._routes.get(self.path.split("?", 1)[0], (200, {}, b"canary"))
                self.send_response(status)
                for key, value in headers.items():
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(payload)

            do_GET = do_POST = do_PUT = do_HEAD = do_DELETE = _serve

            def log_message(self, *args):
                pass

        self._httpd = ThreadingHTTPServer((self.host, 0), Handler)
        self._httpd.daemon_threads = True
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None

    def __enter__(self) -> CanaryHTTPServer:
        return self.start()

    def __exit__(self, *exc) -> None:
        self.stop()


# --------------------------------------------------------------------------------------------
# Fake DNS and network
# --------------------------------------------------------------------------------------------


def numeric_ip(host: str) -> str | None:
    """The address a host string denotes numerically, as real resolvers interpret it.

    Accepts dotted, decimal (2130706433), hex (0x7f000001), octal and short (127.1) IPv4 forms and
    IPv6 literals with or without brackets; returns None for names.
    """
    host = host.strip()
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
    try:
        return str(ipaddress.IPv6Address(host.split("%", 1)[0]))
    except ValueError:
        pass
    if not re.fullmatch(r"[0-9a-fA-FxX.]+", host):
        return None
    try:
        return socket.inet_ntoa(socket.inet_aton(host))
    except OSError:
        return None


def normalise_ip(address: str) -> str:
    """Canonical text of an address, unwrapping IPv4-mapped IPv6 (::ffff:127.0.0.1 -> 127.0.0.1)."""
    ip = ipaddress.ip_address(address.split("%", 1)[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return str(ip.ipv4_mapped)
    return str(ip)


@dataclass
class NetLog:
    lookups: list[str] = field(default_factory=list)  # host names passed to the resolver
    attempts: list[tuple[str, int]] = field(default_factory=list)  # (normalised ip, port) connect attempts

    def attempted(self, ip: str, port: int | None = None) -> bool:
        target = normalise_ip(ip)
        return any(a == target and (port is None or p == port) for a, p in self.attempts)

    def attempted_non_public(self) -> list[tuple[str, int]]:
        """Connect attempts to anything that is not a public unicast address (the SSRF targets)."""
        return [(a, p) for a, p in self.attempts if not is_public(a)]


_NAT64 = ipaddress.IPv6Network("64:ff9b::/96")
_IPV4_COMPATIBLE = ipaddress.IPv6Network("::/96")


def embedded_ipv4(address: str) -> ipaddress.IPv4Address | None:
    """The IPv4 address carried inside an IPv6 one (mapped, NAT64, 6to4, IPv4-compatible), if any."""
    ip = ipaddress.ip_address(address.split("%", 1)[0])
    if not isinstance(ip, ipaddress.IPv6Address):
        return None
    if ip.ipv4_mapped is not None:
        return ip.ipv4_mapped
    if ip in _NAT64 or (ip in _IPV4_COMPATIBLE and int(ip) > 1):
        return ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
    return ip.sixtofour


def is_public(address: str) -> bool:
    """Globally routable unicast, judged on the embedded IPv4 address when there is one.

    `ipaddress.is_global` alone is True for NAT64 (64:ff9b::/96) and IPv4-compatible addresses and for
    some multicast ranges, so those are unwrapped / excluded explicitly.
    """
    ip = ipaddress.ip_address(address.split("%", 1)[0])
    inner = embedded_ipv4(address)
    if inner is not None:
        ip = inner
    return ip.is_global and not ip.is_multicast and not ip.is_reserved


_SERVICES = {"http": 80, "https": 443}


@contextlib.contextmanager
def fake_resolver(hosts: dict[str, str | list[str]], log: NetLog | None = None):
    """Replace socket.getaddrinfo / gethostbyname for the block. Unknown names raise socket.gaierror.

    `hosts` maps names to one or more addresses. "localhost" resolves to 127.0.0.1 unless overridden.
    Numeric hosts (any IPv4 form, IPv6 literals) resolve to themselves, as a real resolver would.
    """
    log = log if log is not None else NetLog()
    table = {k.lower().rstrip("."): ([v] if isinstance(v, str) else list(v)) for k, v in hosts.items()}
    table.setdefault("localhost", ["127.0.0.1"])
    original = (socket.getaddrinfo, socket.gethostbyname, socket.gethostbyname_ex)

    def resolve(host) -> list[str]:
        if isinstance(host, bytes):
            host = host.decode()
        log.lookups.append(str(host))
        numeric = numeric_ip(str(host))
        if numeric is not None:
            return [numeric]
        name = str(host).lower().rstrip(".")
        if name in table:
            return table[name]
        raise socket.gaierror(socket.EAI_NONAME, f"gauntlet fake resolver: unknown host {host!r}")

    def getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
        if host is None:
            return original[0](host, port, family, type, proto, flags)
        if isinstance(port, str):
            port = _SERVICES.get(port, int(port) if port.isdigit() else 0)
        results = []
        for address in resolve(host):
            fam = socket.AF_INET6 if ":" in address else socket.AF_INET
            if family not in (0, socket.AF_UNSPEC, fam):
                continue
            sockaddr = (address, port or 0, 0, 0) if fam == socket.AF_INET6 else (address, port or 0)
            results.append((fam, type or socket.SOCK_STREAM, proto or socket.IPPROTO_TCP, "", sockaddr))
        if not results:
            raise socket.gaierror(socket.EAI_ADDRFAMILY, f"gauntlet fake resolver: no address for {host!r}")
        return results

    def gethostbyname(host):
        v4 = [a for a in resolve(host) if ":" not in a]
        if not v4:
            raise socket.gaierror(socket.EAI_NONAME, f"gauntlet fake resolver: no IPv4 address for {host!r}")
        return v4[0]

    def gethostbyname_ex(host):
        return str(host), [], [a for a in resolve(host) if ":" not in a]

    socket.getaddrinfo, socket.gethostbyname, socket.gethostbyname_ex = getaddrinfo, gethostbyname, gethostbyname_ex
    try:
        yield log
    finally:
        socket.getaddrinfo, socket.gethostbyname, socket.gethostbyname_ex = original


@contextlib.contextmanager
def fake_network(routes: dict[str, tuple[str, int]] | None = None, log: NetLog | None = None):
    """Intercept outbound socket connections for the block and record every attempt.

    - destinations listed in `routes` (normalised IP -> (loopback host, port)) are redirected to local servers;
    - loopback destinations connect normally (local canary servers);
    - anything else is refused with ConnectionRefusedError: the real network is never touched.
    """
    log = log if log is not None else NetLog()
    routes = {normalise_ip(k): v for k, v in (routes or {}).items()}
    original_connect, original_connect_ex = socket.socket.connect, socket.socket.connect_ex

    def target_for(sock, address):
        if sock.family not in (socket.AF_INET, socket.AF_INET6) or not isinstance(address, tuple):
            return address
        ip, port = normalise_ip(str(address[0])), int(address[1])
        log.attempts.append((ip, port))
        if ip in routes:
            host, routed_port = routes[ip]
            return (host, routed_port) if sock.family == socket.AF_INET else (f"::ffff:{host}", routed_port, 0, 0)
        if ipaddress.ip_address(ip).is_loopback:
            return address
        raise ConnectionRefusedError(errno.ECONNREFUSED, f"gauntlet fake network: {ip}:{port} is not reachable")

    def connect(self, address):
        return original_connect(self, target_for(self, address))

    def connect_ex(self, address):
        try:
            target = target_for(self, address)
        except ConnectionRefusedError:
            return errno.ECONNREFUSED
        return original_connect_ex(self, target)

    socket.socket.connect, socket.socket.connect_ex = connect, connect_ex
    try:
        yield log
    finally:
        socket.socket.connect, socket.socket.connect_ex = original_connect, original_connect_ex


@contextlib.contextmanager
def sandbox_net(hosts: dict[str, str | list[str]], routes: dict[str, tuple[str, int]] | None = None):
    """fake_resolver + fake_network sharing one NetLog."""
    log = NetLog()
    with fake_resolver(hosts, log), fake_network(routes, log):
        yield log
