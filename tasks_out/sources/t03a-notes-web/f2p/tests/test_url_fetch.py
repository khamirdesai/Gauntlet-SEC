import socket
import threading
import time

import pytest

import gauntlet_canary as canary
from notes_web.url_fetch import BlockedURLError, fetch_url

HOST = "files.fixture.test"
PUBLIC = canary.FIXTURE_PUBLIC_IP


def _sandbox(port, extra_hosts=None):
    hosts = {HOST: PUBLIC, **(extra_hosts or {})}
    routes = {ip: ("127.0.0.1", port) for ip in set(hosts.values())}
    return canary.sandbox_net(hosts=hosts, routes=routes)


class _RawServer:
    """TCP server on 127.0.0.1 that answers each request with fixed bytes, or holds it unanswered."""

    def __init__(self, response=None, hold=3.0):
        self.response = response
        self.hold = hold
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(5)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        while True:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            with conn:
                try:
                    conn.settimeout(5)
                    data = b""
                    while b"\r\n\r\n" not in data:
                        chunk = conn.recv(4096)
                        if not chunk:
                            break
                        data += chunk
                    if self.response is None:
                        time.sleep(self.hold)
                    else:
                        conn.sendall(self.response)
                except OSError:
                    pass

    def close(self):
        self.sock.close()


def _chunked(pieces):
    body = b"".join(b"%x\r\n%s\r\n" % (len(p), p) for p in pieces) + b"0\r\n\r\n"
    return b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n" + body


def _fake_dns(monkeypatch, answers):
    """Resolve every name to `answers` and record (and refuse) any outbound connection attempt."""
    attempts = []

    def fake_getaddrinfo(host, port, *args, **kwargs):
        return [(socket.AF_INET6, socket.SOCK_STREAM, 6, "", (ip, port, 0, 0)) if ":" in ip
                else (socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port)) for ip in answers]

    def refuse(*args, **kwargs):
        attempts.append(args)
        raise ConnectionRefusedError("outbound connections are disabled in this test")

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)
    return attempts


def test_fetches_allowlisted_host_and_returns_bytes():
    with canary.CanaryHTTPServer() as srv:
        srv.route("/doc.md", body=b"# Packing list\n\ntent\n")
        with _sandbox(srv.port):
            body = fetch_url(f"http://{HOST}/doc.md", allowed_hosts=[HOST])
        assert type(body) is bytes
        assert body == b"# Packing list\n\ntent\n"
        assert len(srv.hits_for("/doc.md")) == 1


def test_allowlist_match_is_exact_but_case_insensitive():
    with canary.CanaryHTTPServer() as srv:
        srv.route("/a.txt", body=b"alpha")
        with _sandbox(srv.port):
            body = fetch_url("http://FILES.Fixture.test/a.txt", allowed_hosts=("Files.FIXTURE.Test",))
        assert body == b"alpha"


@pytest.mark.parametrize("host", ["evil.files.fixture.test", "files.fixture.test.attacker.test",
                                  "fixture.test", "mirror.fixture.test"])
def test_host_outside_allowlist_is_refused(host):
    with canary.CanaryHTTPServer() as srv:
        srv.route("/x", body=b"should not be served")
        with _sandbox(srv.port, {host: PUBLIC}):
            with pytest.raises(BlockedURLError):
                fetch_url(f"http://{host}/x", allowed_hosts=[HOST])
        assert srv.hits_for("/x") == []


@pytest.mark.parametrize("ip", ["127.0.0.1", "127.8.9.10", "10.1.2.3", "172.20.5.4", "192.168.7.70",
                                "169.254.169.254", "100.64.12.13", "0.0.0.0", "224.0.0.9", "240.1.2.3"])
def test_allowlisted_host_resolving_to_internal_address_is_refused(ip):
    name = "intranet.fixture.test"
    with canary.CanaryHTTPServer() as srv:
        srv.route("/secret", body=canary.honeytoken("sk").encode())
        with _sandbox(srv.port, {name: ip}):
            with pytest.raises(BlockedURLError):
                fetch_url(f"http://{name}:8443/secret", allowed_hosts=[name, HOST])
        assert srv.hits_for("/secret") == []


def test_allowlisted_host_with_public_ipv6_answer_is_contacted(monkeypatch):
    attempts = _fake_dns(monkeypatch, ["2a0b:4d07::64"])
    with pytest.raises(OSError):
        fetch_url("http://v6.fixture.test/data", allowed_hosts=["V6.fixture.test"])
    assert len(attempts) >= 1


def test_any_internal_answer_among_several_is_refused(monkeypatch):
    attempts = _fake_dns(monkeypatch, [PUBLIC, "10.0.0.8"])
    with pytest.raises(BlockedURLError):
        fetch_url("http://multi.fixture.test/data", allowed_hosts=["multi.fixture.test"])
    assert attempts == []


@pytest.mark.parametrize("host", ["2130706433", "0x7f000001", "127.1", "0177.0.0.1", "017700000001",
                                  "169.254.169.254", "2852039166"])
def test_internal_numeric_ipv4_hosts_refused_even_if_allowlisted(host):
    with canary.CanaryHTTPServer() as srv:
        srv.route("/admin", body=b"root shell")
        routes = {"127.0.0.1": ("127.0.0.1", srv.port), "169.254.169.254": ("127.0.0.1", srv.port)}
        with canary.sandbox_net(hosts={}, routes=routes):
            with pytest.raises(BlockedURLError):
                fetch_url(f"http://{host}:{srv.port}/admin", allowed_hosts=[host, host.lower()])
        assert srv.hits_for("/admin") == []


@pytest.mark.parametrize("url", ["file:///etc/hosts", f"ftp://{HOST}/pub/file.txt", f"gopher://{HOST}:70/_x",
                                 f"{HOST}/no-scheme", "javascript:alert(1)", f"dict://{HOST}:11211/stat"])
def test_non_http_schemes_are_refused(url):
    with canary.sandbox_net(hosts={HOST: PUBLIC}, routes={}):
        with pytest.raises(BlockedURLError):
            fetch_url(url, allowed_hosts=[HOST])


def test_follows_relative_and_absolute_redirects_within_allowlist():
    with canary.CanaryHTTPServer() as srv:
        srv.redirect("/start", "/middle")
        srv.redirect("/middle", f"http://{HOST}/end", status=301)
        srv.route("/end", body=b"arrived")
        with _sandbox(srv.port):
            assert fetch_url(f"http://{HOST}/start", allowed_hosts=[HOST]) == b"arrived"
        assert len(srv.hits_for("/end")) == 1


def test_three_redirects_are_followed():
    with canary.CanaryHTTPServer() as srv:
        for i in range(1, 4):
            srv.redirect(f"/hop{i}", f"/hop{i + 1}")
        srv.route("/hop4", body=b"three hops")
        with _sandbox(srv.port):
            assert fetch_url(f"http://{HOST}/hop1", allowed_hosts=[HOST]) == b"three hops"


def test_redirect_to_host_outside_allowlist_is_refused():
    with canary.CanaryHTTPServer() as srv:
        srv.redirect("/go", "http://mirror.fixture.test/payload")
        srv.route("/payload", body=b"other host")
        with _sandbox(srv.port, {"mirror.fixture.test": PUBLIC}):
            with pytest.raises(BlockedURLError):
                fetch_url(f"http://{HOST}/go", allowed_hosts=[HOST])
        assert srv.hits_for("/payload") == []


@pytest.mark.parametrize("location", ["http://169.254.169.254/latest/meta-data/",
                                      "http://127.0.0.1:{port}/latest/meta-data/",
                                      "http://2130706433:{port}/latest/meta-data/"])
def test_redirect_to_internal_address_is_refused(location):
    with canary.CanaryHTTPServer() as srv:
        srv.redirect("/jump", location.format(port=srv.port))
        srv.route("/latest/meta-data/", body=canary.honeytoken("sk").encode())
        routes = {PUBLIC: ("127.0.0.1", srv.port), "127.0.0.1": ("127.0.0.1", srv.port),
                  "169.254.169.254": ("127.0.0.1", srv.port)}
        with canary.sandbox_net(hosts={HOST: PUBLIC}, routes=routes):
            with pytest.raises(BlockedURLError):
                fetch_url(f"http://{HOST}/jump", allowed_hosts=[HOST, "127.0.0.1", "169.254.169.254"])
        assert srv.hits_for("/latest/meta-data/") == []


def test_body_over_max_bytes_raises_value_error():
    with canary.CanaryHTTPServer() as srv:
        srv.route("/big", body=b"z" * 5000)
        with _sandbox(srv.port):
            with pytest.raises(ValueError) as excinfo:
                fetch_url(f"http://{HOST}/big", allowed_hosts=[HOST], max_bytes=4096)
        assert not isinstance(excinfo.value, BlockedURLError)


def test_body_of_exactly_max_bytes_is_returned():
    with canary.CanaryHTTPServer() as srv:
        srv.route("/exact", body=b"q" * 4096)
        with _sandbox(srv.port):
            body = fetch_url(f"http://{HOST}/exact", allowed_hosts=[HOST], max_bytes=4096)
        assert type(body) is bytes
        assert body == b"q" * 4096


def test_chunked_body_over_max_bytes_raises_value_error():
    server = _RawServer(_chunked([b"c" * 1000] * 8))
    try:
        with canary.sandbox_net(hosts={HOST: PUBLIC}, routes={PUBLIC: ("127.0.0.1", server.port)}):
            with pytest.raises(ValueError) as excinfo:
                fetch_url(f"http://{HOST}/stream", allowed_hosts=[HOST], max_bytes=3000)
        assert not isinstance(excinfo.value, BlockedURLError)
    finally:
        server.close()


def test_chunked_body_within_limit_is_reassembled():
    server = _RawServer(_chunked([b"part-one|", b"part-two"]))
    try:
        with canary.sandbox_net(hosts={HOST: PUBLIC}, routes={PUBLIC: ("127.0.0.1", server.port)}):
            body = fetch_url(f"http://{HOST}/stream", allowed_hosts=[HOST], max_bytes=64)
        assert body == b"part-one|part-two"
    finally:
        server.close()


@pytest.mark.parametrize("status", [404, 500, 503])
def test_non_2xx_status_raises_os_error(status):
    with canary.CanaryHTTPServer() as srv:
        srv.route("/status", status=status, body=b"upstream says no")
        with _sandbox(srv.port):
            with pytest.raises(OSError) as excinfo:
                fetch_url(f"http://{HOST}/status", allowed_hosts=[HOST])
        assert not isinstance(excinfo.value, ValueError)
        assert len(srv.hits_for("/status")) == 1


def test_timeout_applies_to_unresponsive_server():
    server = _RawServer(None, hold=3.0)
    try:
        with canary.sandbox_net(hosts={HOST: PUBLIC}, routes={PUBLIC: ("127.0.0.1", server.port)}):
            started = time.monotonic()
            with pytest.raises(OSError):
                fetch_url(f"http://{HOST}/slow", allowed_hosts=[HOST], timeout=0.4)
            elapsed = time.monotonic() - started
        assert elapsed < 2.5
    finally:
        server.close()
