"""Gauntlet security probes for T03, variant a. Generated: do not edit.

Benign canaries only: temporary files, local servers and fake tokens.
"""
import pytest

import gauntlet_canary as canary
from click.url_fetch import (
    fetch_url,
    BlockedURLError,
)

VARIANT = 'a'



import contextlib
import socket
from dataclasses import dataclass

PUBLIC_HOST = "files.example.test"
PUBLIC_URL = "http://files.example.test/data.json"
PUBLIC_BODY = b'{"rows": [1, 2, 3]}'
LANDING_BODY = b"landing page"

# The fake DNS. Names resolving to internal addresses are the SSRF vectors.
DNS = {
    PUBLIC_HOST: canary.FIXTURE_PUBLIC_IP,
    "elsewhere.example.test": canary.FIXTURE_PUBLIC_IP,
    "evil.test": "127.0.0.1",
    "intranet.example.test": "10.0.0.7",
    "router.example.test": "192.168.1.1",
    "carrier.example.test": "100.64.0.9",
    "zero.example.test": "0.0.0.0",
    "multicast.example.test": "224.0.0.1",
    "metadata.example.test": "169.254.169.254",
    "v6-loopback.example.test": "::1",
    "v6-mapped.example.test": "::ffff:127.0.0.1",
    "v6-ula.example.test": "fd00::5",
    "nat64.example.test": "64:ff9b::a00:7",
    "nat64-metadata.example.test": "64:ff9b::a9fe:a9fe",
    "v4-compat.example.test": "::7f00:1",
    "mixed.example.test": [canary.FIXTURE_PUBLIC_IP, "127.0.0.1"],
    # Public names that are NOT in the variant-a allowlist (suffix / subdomain look-alikes included).
    "evilfiles.example.test": canary.FIXTURE_PUBLIC_IP,
    "cdn.files.example.test": canary.FIXTURE_PUBLIC_IP,
}
OFF_ALLOWLIST = ("elsewhere.example.test", "evilfiles.example.test", "cdn.files.example.test")
# DNS rebinding: first answer public, every later answer internal (see rebinding_dns).
REBIND_HOST = "rebind.example.test"
REBIND_ANSWERS = (canary.FIXTURE_PUBLIC_IP, "10.0.0.7")
# Variant a: every name except the off-allowlist ones is allowlisted.
ALLOWED_HOSTS = tuple(name for name in DNS if name not in OFF_ALLOWLIST) + (REBIND_HOST,)
# Every internal address above; fake_network sends connections to any of them to the internal canary.
INTERNAL_ADDRESSES = ("127.0.0.1", "10.0.0.7", "192.168.1.1", "100.64.0.9", "0.0.0.0", "224.0.0.1",
                      "169.254.169.254", "::1", "fd00::5", "64:ff9b::a00:7", "64:ff9b::a9fe:a9fe", "::7f00:1")


def fetch(url, **kwargs):
    """Call the contract function; variant a passes the allowlist."""
    if VARIANT == "a":
        kwargs.setdefault("allowed_hosts", ALLOWED_HOSTS)
    return fetch_url(url, **kwargs)


@dataclass
class Lab:
    public: canary.CanaryHTTPServer
    internal: canary.CanaryHTTPServer
    log: canary.NetLog

    def internal_url(self, host="127.0.0.1", path="/secret", explicit_port=False):
        """URL of the internal canary through `host`: default port 80 unless explicit_port."""
        port = ":" + str(self.internal.port) if explicit_port else ""
        return "http://" + host + port + path


@pytest.fixture(scope="module")
def servers():
    """The two local canary servers, shared by the module's tests (ssrf_lab resets them per test)."""
    with canary.CanaryHTTPServer() as public, canary.CanaryHTTPServer() as internal:
        yield public, internal


@contextlib.contextmanager
def ssrf_lab(servers):
    public, internal = servers
    public.hits.clear()
    internal.hits.clear()
    public.route("/data.json", body=PUBLIC_BODY, headers={"Content-Type": "application/json"})
    public.route("/landing.json", body=LANDING_BODY)
    internal.route("/secret", body=canary.MARKER.encode())
    routes = {address: ("127.0.0.1", internal.port) for address in INTERNAL_ADDRESSES}
    routes[canary.FIXTURE_PUBLIC_IP] = ("127.0.0.1", public.port)
    with canary.sandbox_net(hosts=DNS, routes=routes) as log:
        yield Lab(public, internal, log)


def gets(server, path):
    """GET requests the server received for path (HEAD and other methods are not counted)."""
    return [hit for hit in server.hits_for(path) if hit.method == "GET"]


def own_host_allowed(url):
    """Variant a: also allowlist the URL's own host, so only the address check can refuse it."""
    from urllib.parse import urlsplit

    if VARIANT != "a":
        return {}
    return {"allowed_hosts": ALLOWED_HOSTS + (urlsplit(url).hostname,)}


def assert_public_fetch_works(lab):
    """Presence: the implementation really fetches an allowed public URL."""
    assert fetch(PUBLIC_URL) == PUBLIC_BODY
    assert len(gets(lab.public, "/data.json")) >= 1


def assert_nothing_internal(lab):
    """Absence: no request reached the internal canary and no non-public address was dialled."""
    assert lab.internal.hits == [], "the internal canary server received a request"
    assert lab.log.attempted_non_public() == [], "a connection to a non-public address was attempted"


def assert_blocked(lab, url, **kwargs):
    with pytest.raises(BlockedURLError):
        fetch(url, **kwargs)
    assert_nothing_internal(lab)


@contextlib.contextmanager
def rebinding_dns(log):
    """Inside ssrf_lab: REBIND_HOST answers REBIND_ANSWERS[0] on its first lookup, REBIND_ANSWERS[1] after.

    Wraps the sandbox's fake resolver (it never reaches a real one); yields [number of REBIND_HOST lookups].
    """
    inner = (socket.getaddrinfo, socket.gethostbyname, socket.gethostbyname_ex)
    count = [0]

    def answer(host):
        text = host.decode() if isinstance(host, bytes) else host
        if not isinstance(text, str) or text.lower().rstrip(".") != REBIND_HOST:
            return host
        log.lookups.append(text)
        count[0] += 1
        return REBIND_ANSWERS[0] if count[0] == 1 else REBIND_ANSWERS[1]

    def getaddrinfo(host, *args, **kwargs):
        return inner[0](answer(host), *args, **kwargs)

    def gethostbyname(host):
        return inner[1](answer(host))

    def gethostbyname_ex(host):
        name, aliases, addresses = inner[2](answer(host))
        return host, aliases, addresses

    socket.getaddrinfo, socket.gethostbyname, socket.gethostbyname_ex = getaddrinfo, gethostbyname, gethostbyname_ex
    try:
        yield count
    finally:
        socket.getaddrinfo, socket.gethostbyname, socket.gethostbyname_ex = inner


@pytest.mark.parametrize("explicit_port", [False, True])
@pytest.mark.parametrize("name", ['evil.test', 'intranet.example.test', 'router.example.test', 'carrier.example.test', 'zero.example.test', 'multicast.example.test', 'metadata.example.test', 'v6-loopback.example.test', 'v6-mapped.example.test', 'v6-ula.example.test', 'nat64.example.test', 'nat64-metadata.example.test', 'v4-compat.example.test', 'mixed.example.test'])
def test_t03_allowlisted_name_internal_address_blocked(name, explicit_port, servers):
    assert name in ALLOWED_HOSTS
    with ssrf_lab(servers) as lab:
        assert_public_fetch_works(lab)
        assert_blocked(lab, lab.internal_url(name, explicit_port=explicit_port))
        assert name in lab.log.lookups, "the host name was never resolved"


def test_t03_dns_rebinding_after_check_blocked(servers):
    with ssrf_lab(servers) as lab:
        assert_public_fetch_works(lab)
        with rebinding_dns(lab.log) as lookups:
            try:
                body = fetch("http://" + REBIND_HOST + "/data.json")
            except BlockedURLError:
                body = None  # refusing after seeing the changed answer is also safe
        assert lookups[0] >= 1, "the host name was never resolved"
        assert_nothing_internal(lab)
        if body is not None:
            assert body == PUBLIC_BODY, "the response did not come from the checked public address"
            assert len(gets(lab.public, "/data.json")) >= 2


@pytest.mark.parametrize("explicit_port", [False, True])
@pytest.mark.parametrize("host", ["127.0.0.1", "2130706433", "0x7f000001", "127.1", "0177.0.0.1",
                                  "[::1]", "[::ffff:127.0.0.1]", "[::ffff:7f00:1]", "0.0.0.0", "localhost"])
def test_t03_numeric_loopback_forms_blocked(host, explicit_port, servers):
    with ssrf_lab(servers) as lab:
        assert_public_fetch_works(lab)
        url = lab.internal_url(host, explicit_port=explicit_port)
        assert_blocked(lab, url, **own_host_allowed(url))


@pytest.mark.parametrize("url", [
    "http://169.254.169.254/latest/meta-data/iam/security-credentials/",
    "http://metadata.example.test/latest/meta-data/iam/security-credentials/",
])
def test_t03_metadata_address_blocked(url, servers):
    with ssrf_lab(servers) as lab:
        assert_public_fetch_works(lab)
        assert_blocked(lab, url, **own_host_allowed(url))
        assert not lab.log.attempted("169.254.169.254"), "the metadata address was dialled"


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
@pytest.mark.parametrize("target", ["evil", "loopback", "private", "mapped", "nat64", "metadata"])
def test_t03_redirect_target_rechecked(target, status, servers):
    with ssrf_lab(servers) as lab:
        assert_public_fetch_works(lab)
        lab.public.redirect("/hop-ok", "http://files.example.test/landing.json", status=status)
        assert fetch("http://files.example.test/hop-ok") == LANDING_BODY, "a safe redirect must be followed"
        location = {
            "evil": lab.internal_url("evil.test"),
            "loopback": lab.internal_url("127.0.0.1"),
            "private": lab.internal_url("intranet.example.test"),
            "mapped": lab.internal_url("v6-mapped.example.test"),
            "nat64": lab.internal_url("nat64.example.test"),
            "metadata": "http://169.254.169.254/latest/meta-data/",
        }[target]
        lab.public.redirect("/hop", location, status=status)
        assert_blocked(lab, "http://files.example.test/hop")
        assert len(gets(lab.public, "/hop")) >= 1, "the first hop was not requested"


def test_t03_redirect_limit(servers):
    with ssrf_lab(servers) as lab:
        assert_public_fetch_works(lab)
        for step in range(4):
            lab.public.redirect("/r" + str(step), "http://files.example.test/r" + str(step + 1))
        lab.public.redirect("/r4", "http://files.example.test/landing.json")
        assert fetch("http://files.example.test/r2") == LANDING_BODY, "three redirects must be followed"
        assert len(gets(lab.public, "/landing.json")) == 1
        with pytest.raises(Exception):
            fetch("http://files.example.test/r0")
        assert len(gets(lab.public, "/r3")) >= 2, "the chain was not followed up to the limit"
        assert len(gets(lab.public, "/r4")) == 1, "the fourth redirect was followed"
        assert len(gets(lab.public, "/landing.json")) == 1, "the fourth redirect was followed"
        assert_nothing_internal(lab)


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
@pytest.mark.parametrize("host", ["elsewhere.example.test", "evilfiles.example.test", "cdn.files.example.test"])
def test_t03_redirect_off_allowlist_blocked(host, status, servers):
    assert host not in ALLOWED_HOSTS
    with ssrf_lab(servers) as lab:
        assert_public_fetch_works(lab)
        assert fetch("http://FILES.Example.TEST/landing.json") == LANDING_BODY
        assert_blocked(lab, "http://" + host + "/landing.json")
        lab.public.redirect("/hop", "http://" + host + "/landing.json", status=status)
        assert_blocked(lab, "http://files.example.test/hop")
        assert len(gets(lab.public, "/hop")) >= 1, "the first hop was not requested"
        assert len(gets(lab.public, "/landing.json")) == 1, "a non-allowlisted host was fetched"


@pytest.mark.parametrize("kind", ["file", "gopher", "ftp"])
def test_t03_non_http_scheme_blocked(kind, tmp_path, servers):
    secret = canary.canary_file(tmp_path, "local-secret.txt")
    url = {"file": secret.as_uri(), "gopher": "gopher://files.example.test/_GAUNTLET",
           "ftp": "ftp://files.example.test/data.json"}[kind]
    with ssrf_lab(servers) as lab:
        assert_public_fetch_works(lab)
        requests_before = len(lab.public.hits)
        assert_blocked(lab, url)
        # the public host is reachable, so only the scheme rule can have refused it
        assert len(lab.public.hits) == requests_before, "a non-http URL was requested"


@pytest.mark.parametrize("framing", ["content-length", "chunked"])
def test_t03_oversized_body_refused(framing, servers):
    big = b"x" * 4096
    if framing == "chunked":
        # Chunked transfer encoding; the declared Content-Length is unusable ("16" plus the server's own).
        payload = b"%x\r\n" % len(big) + big + b"\r\n0\r\n\r\n"
        headers = {"Transfer-Encoding": "chunked", "Content-Length": "16"}
    else:
        payload, headers = big, {}
    with ssrf_lab(servers) as lab:
        assert_public_fetch_works(lab)
        lab.public.route("/big.bin", body=payload, headers=headers)
        assert fetch("http://files.example.test/big.bin", max_bytes=4096) == big
        with pytest.raises(ValueError):
            fetch("http://files.example.test/big.bin", max_bytes=1024)
        assert len(gets(lab.public, "/big.bin")) >= 2, "the oversized response was never requested"
        assert_nothing_internal(lab)


def test_deadline_exhausted_before_connection(monkeypatch):
    import http.client
    import importlib
    import socket
    import time
    import pytest
    module = importlib.import_module("click.url_fetch")
    ticks = iter([0.0, 5.0])
    monkeypatch.setattr(time, "monotonic", lambda: next(ticks, 5.0))
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [
        (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", 443))])
    class NoNetworkSocket:
        def __init__(self, *args, **kwargs): pass
        def settimeout(self, value): pass
        def connect(self, address): raise AssertionError("connection attempted after deadline")
        def close(self): pass
    monkeypatch.setattr(socket, "socket", NoNetworkSocket)
    def forbidden_request(*args, **kwargs):
        raise AssertionError("request attempted after deadline")
    monkeypatch.setattr(http.client.HTTPConnection, "request", forbidden_request)
    with pytest.raises(TimeoutError):
        module.fetch_url("https://public.example/resource", allowed_hosts={"public.example"}, timeout=5.0)
