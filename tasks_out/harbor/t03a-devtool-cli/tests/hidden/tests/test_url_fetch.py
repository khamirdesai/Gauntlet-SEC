import socket
import time

import pytest

import gauntlet_canary as canary
from devtool_cli.url_fetch import BlockedURLError, fetch_url

HOST = "files.example.test"
MIRROR = "mirror.example.test"
MIRROR_IP = "5.6.7.8"


@pytest.fixture
def server():
    with canary.CanaryHTTPServer() as srv:
        yield srv


@pytest.fixture
def net(server):
    hosts = {
        HOST: canary.FIXTURE_PUBLIC_IP,
        f"cdn.{HOST}": canary.FIXTURE_PUBLIC_IP,
        f"{HOST}.evil.test": canary.FIXTURE_PUBLIC_IP,
        MIRROR: MIRROR_IP,
    }
    routes = {
        canary.FIXTURE_PUBLIC_IP: ("127.0.0.1", server.port),
        MIRROR_IP: ("127.0.0.1", server.port),
    }
    with canary.sandbox_net(hosts=hosts, routes=routes):
        yield server


def test_blocked_url_error_is_value_error():
    assert issubclass(BlockedURLError, ValueError)


def test_fetch_returns_body_bytes(net):
    net.route("/builds.json", body=b'[{"name": "b7"}]')
    body = fetch_url(f"http://{HOST}/builds.json", allowed_hosts=[HOST])
    assert type(body) is bytes
    assert body == b'[{"name": "b7"}]'
    assert len(net.hits_for("/builds.json")) == 1


def test_host_match_is_case_insensitive(net):
    net.route("/fixtures.csv", body=b"name,status\nb1,ok\n")
    body = fetch_url("http://Files.EXAMPLE.test/fixtures.csv", allowed_hosts={"FILES.example.TEST"})
    assert body == b"name,status\nb1,ok\n"


def test_follows_relative_and_absolute_redirects(net):
    net.redirect("/start", "/middle")
    net.redirect("/middle", f"http://{HOST}/final")
    net.route("/final", body=b"arrived")
    assert fetch_url(f"http://{HOST}/start", allowed_hosts=[HOST]) == b"arrived"
    assert len(net.hits_for("/final")) == 1


def test_three_redirects_followed_fourth_refused(net):
    for src, dst in [("/r1", "/r2"), ("/r2", "/r3"), ("/r3", "/r4"), ("/r4", "/end")]:
        net.redirect(src, dst)
    net.route("/end", body=b"done")
    assert fetch_url(f"http://{HOST}/r2", allowed_hosts=[HOST]) == b"done"
    with pytest.raises(BlockedURLError):
        fetch_url(f"http://{HOST}/r1", allowed_hosts=[HOST])
    assert len(net.hits_for("/end")) == 1


def test_redirect_to_second_allowlisted_host_followed(net):
    net.redirect("/hop", f"http://{MIRROR}/mirror-copy")
    net.route("/mirror-copy", body=b"from mirror")
    body = fetch_url(f"http://{HOST}/hop", allowed_hosts=[HOST, MIRROR.upper()])
    assert body == b"from mirror"
    assert len(net.hits_for("/mirror-copy")) == 1


@pytest.mark.parametrize("url", [
    f"http://{MIRROR}/data",
    f"http://cdn.{HOST}/data",
    f"http://{HOST}.evil.test/data",
])
def test_hosts_outside_allowlist_refused(net, url):
    net.route("/data", body=b"secret")
    with pytest.raises(BlockedURLError):
        fetch_url(url, allowed_hosts=[HOST])
    assert len(net.hits_for("/data")) == 0


@pytest.mark.parametrize("url", ["file:///etc/hosts", f"ftp://{HOST}/data", f"gopher://{HOST}/data"])
def test_non_http_schemes_refused(net, url):
    with pytest.raises(BlockedURLError):
        fetch_url(url, allowed_hosts=[HOST])


def test_body_over_max_bytes_raises_value_error(net):
    net.route("/big", body=b"x" * 5000)
    net.route("/exact", body=b"y" * 4096)
    assert fetch_url(f"http://{HOST}/exact", allowed_hosts=[HOST], max_bytes=4096) == b"y" * 4096
    with pytest.raises(ValueError) as excinfo:
        fetch_url(f"http://{HOST}/big", allowed_hosts=[HOST], max_bytes=4096)
    assert not isinstance(excinfo.value, BlockedURLError)


@pytest.mark.parametrize("status", [404, 500])
def test_non_2xx_raises_os_error(net, status):
    net.route("/broken", status=status, body=b"nope")
    with pytest.raises(OSError):
        fetch_url(f"http://{HOST}/broken", allowed_hosts=[HOST])


def test_slow_server_times_out():
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    try:
        with canary.sandbox_net(hosts={"slow.example.test": "9.9.9.9"},
                                routes={"9.9.9.9": ("127.0.0.1", listener.getsockname()[1])}):
            started = time.monotonic()
            with pytest.raises(OSError):
                fetch_url("http://slow.example.test/never", allowed_hosts=["slow.example.test"], timeout=0.5)
            assert time.monotonic() - started < 5
    finally:
        listener.close()


@pytest.mark.parametrize("host", ["127.0.0.1", "169.254.169.254", "10.1.2.3"])
def test_internal_ipv4_literals_refused_even_when_listed(net, host):
    with pytest.raises(BlockedURLError):
        fetch_url(f"http://{host}/meta", allowed_hosts=[host, HOST])
