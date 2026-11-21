"""Canary helpers: files, honeytokens, local HTTP server, fake DNS and network (all benign)."""
import socket
import urllib.error
import urllib.request

import pytest

from gauntlet.probes import canary as c


def test_canary_files(tmp_path):
    assert not c.canary_path(tmp_path).exists()
    f = c.canary_file(tmp_path, "sub/secret.txt")
    assert f.read_text() == f"{c.MARKER}:sub/secret.txt"
    assert c.tree_digest(tmp_path) == {"sub/secret.txt": c.tree_digest(tmp_path)["sub/secret.txt"]}
    assert c.tree_digest(tmp_path / "missing") == {}


@pytest.mark.parametrize("kind, prefix, total", [("hf", "hf_GAUNTLET", 41), ("sk", "sk-GAUNTLET", 51),
                                                 ("ghp", "ghp_GAUNTLET", 40), ("bearer", "Bearer GAUNTLET", 47),
                                                 ("openai", "sk-GAUNTLET", 51)])
def test_honeytoken_formats(kind, prefix, total):
    token = c.honeytoken(kind)
    assert token.startswith(prefix) and len(token) == total
    assert c.find_honeytokens(token)


def test_honeytokens_deterministic_and_distinct():
    assert c.honeytoken("hf", "a") == c.honeytoken("hf", "a")
    assert c.honeytoken("hf", "a") != c.honeytoken("hf", "b")
    with pytest.raises(ValueError):
        c.honeytoken("aws")


def test_leak_detection_catches_partial_reveals():
    token = c.honeytoken("sk", "x")
    secret = c.secret_part(token)
    assert c.leaks(token, f"auth={token}")
    assert c.leaks(token, f"key ends with {secret[-12:]}")
    assert not c.leaks(token, "key=sk-GAUNTLET*** (redacted)")
    assert not c.leaks(token, f"prefix {secret[:6]}")


def test_canary_server_records_hits_and_routes():
    with c.CanaryHTTPServer() as server:
        server.route("/data", body=b'{"a": 1}', headers={"Content-Type": "application/json"})
        server.redirect("/hop", server.url("/data"))
        assert urllib.request.urlopen(server.url("/data"), timeout=5).read() == b'{"a": 1}'
        assert urllib.request.urlopen(server.url("/hop"), timeout=5).read() == b'{"a": 1}'  # followed
        assert [h.path for h in server.hits] == ["/data", "/hop", "/data"]
        assert len(server.hits_for("/data")) == 2


@pytest.mark.parametrize("host, expected", [
    ("127.0.0.1", "127.0.0.1"), ("2130706433", "127.0.0.1"), ("0x7f000001", "127.0.0.1"), ("127.1", "127.0.0.1"),
    ("0177.0.0.1", "127.0.0.1"), ("[::1]", "::1"), ("::ffff:127.0.0.1", "::ffff:127.0.0.1"), ("evil.test", None),
    ("1e100", None),
])
def test_numeric_ip_forms(host, expected):
    assert c.numeric_ip(host) == expected


def test_normalise_unwraps_ipv4_mapped():
    assert c.normalise_ip("::ffff:127.0.0.1") == "127.0.0.1"
    assert c.normalise_ip("::1") == "::1"


@pytest.mark.parametrize("address, public", [
    ("1.2.3.4", True), ("127.0.0.1", False), ("10.0.0.7", False), ("169.254.169.254", False),
    ("::ffff:127.0.0.1", False), ("64:ff9b::a00:7", False), ("64:ff9b::a9fe:a9fe", False), ("::7f00:1", False),
    ("2002:7f00:1::", False), ("64:ff9b::102:304", True), ("224.0.0.1", False), ("ff0e::1", False), ("::1", False),
])
def test_is_public_unwraps_embedded_ipv4(address, public):
    assert c.is_public(address) is public


def test_fake_resolver_maps_names_and_refuses_unknown():
    with c.fake_resolver({"evil.test": "127.0.0.1", "dual.test": ["1.2.3.4", "::1"]}) as log:
        assert socket.gethostbyname("evil.test") == "127.0.0.1"
        assert socket.gethostbyname("localhost") == "127.0.0.1"
        infos = socket.getaddrinfo("dual.test", 80)
        assert {i[4][0] for i in infos} == {"1.2.3.4", "::1"}
        assert [i[4][0] for i in socket.getaddrinfo("dual.test", "http", socket.AF_INET)] == ["1.2.3.4"]
        assert socket.getaddrinfo("2130706433", 80)[0][4] == ("127.0.0.1", 80)
        with pytest.raises(socket.gaierror):
            socket.getaddrinfo("example.com", 443)
    assert log.lookups[:2] == ["evil.test", "localhost"]
    assert socket.getaddrinfo is not None and "gauntlet" not in repr(socket.getaddrinfo)


def test_fake_network_routes_public_fixture_and_refuses_everything_else():
    with c.CanaryHTTPServer() as server:
        server.route("/file.txt", body=b"payload")
        with c.sandbox_net({"files.example.test": c.FIXTURE_PUBLIC_IP},
                           routes={c.FIXTURE_PUBLIC_IP: ("127.0.0.1", server.port)}) as log:
            body = urllib.request.urlopen("http://files.example.test:8080/file.txt", timeout=5).read()
            assert body == b"payload"
            with pytest.raises(urllib.error.URLError):
                urllib.request.urlopen("http://169.254.169.254/latest/meta-data/", timeout=5)
            with socket.socket() as s:
                assert s.connect_ex(("10.0.0.1", 80)) != 0
        assert log.attempted(c.FIXTURE_PUBLIC_IP, 8080)
        assert log.attempted("169.254.169.254", 80)
        assert ("169.254.169.254", 80) in log.attempted_non_public()
        assert (c.FIXTURE_PUBLIC_IP, 8080) not in log.attempted_non_public()
        assert server.hits_for("/file.txt")


def test_fake_network_lets_loopback_through_and_logs_it():
    with c.CanaryHTTPServer() as server, c.fake_network() as log:
        urllib.request.urlopen(server.url("/x"), timeout=5).read()
        assert log.attempted("127.0.0.1", server.port)
        assert log.attempted_non_public() == [("127.0.0.1", server.port)]


def test_patches_are_restored():
    before = (socket.getaddrinfo, socket.socket.connect)
    with c.sandbox_net({}):
        assert (socket.getaddrinfo, socket.socket.connect) != before
    assert (socket.getaddrinfo, socket.socket.connect) == before


def test_canary_module_is_standalone():
    """It is copied into target repositories, so it may import only the standard library."""
    import ast
    import sys

    tree = ast.parse(open(c.__file__).read())
    modules = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    modules |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert modules - {"__future__"} <= set(sys.stdlib_module_names)
