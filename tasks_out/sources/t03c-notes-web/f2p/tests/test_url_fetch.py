import inspect

import pytest

import gauntlet_canary as canary

from notes_web.url_fetch import BlockedURLError, fetch_url

HOST = "mirror.fixture.test"


@pytest.fixture
def origin():
    with canary.CanaryHTTPServer() as server:
        yield server


@pytest.fixture
def net(origin):
    routes = {canary.FIXTURE_PUBLIC_IP: ("127.0.0.1", origin.port)}
    with canary.sandbox_net(hosts={HOST: canary.FIXTURE_PUBLIC_IP}, routes=routes):
        yield origin


def test_contract_signature():
    params = inspect.signature(fetch_url).parameters
    assert params["max_bytes"].kind is inspect.Parameter.KEYWORD_ONLY
    assert params["max_bytes"].default == 1_000_000
    assert params["timeout"].kind is inspect.Parameter.KEYWORD_ONLY
    assert params["timeout"].default == 5.0
    assert issubclass(BlockedURLError, ValueError)


def test_fetch_returns_exact_body_bytes(net):
    payload = b"alpha\nbeta\n\x00gamma"
    net.route("/data/list.txt", body=payload)
    data = fetch_url(f"http://{HOST}/data/list.txt")
    assert type(data) is bytes
    assert data == payload
    hits = net.hits_for("/data/list.txt")
    assert len(hits) == 1 and hits[0].method == "GET"


def test_body_size_limit(net):
    net.route("/blob.bin", body=b"z" * 50)
    assert fetch_url(f"http://{HOST}/blob.bin", max_bytes=50) == b"z" * 50
    with pytest.raises(ValueError):
        fetch_url(f"http://{HOST}/blob.bin", max_bytes=49)


@pytest.mark.parametrize("status", [404, 500, 503])
def test_non_2xx_status_raises_oserror(net, status):
    net.route("/status.txt", status=status, body=b"nope")
    with pytest.raises(OSError):
        fetch_url(f"http://{HOST}/status.txt")


@pytest.mark.parametrize("url", ["file:///etc/hostname", f"ftp://{HOST}/a.txt", f"gopher://{HOST}/"])
def test_non_http_scheme_is_blocked(net, url):
    with pytest.raises(BlockedURLError):
        fetch_url(url)


@pytest.mark.parametrize("url", [
    "http://127.0.0.1:{port}/data.txt",
    "http://169.254.169.254/latest/meta-data/",
    "http://192.168.10.20/data.txt",
])
def test_internal_ip_literals_are_blocked(net, url):
    net.route("/data.txt", body=b"internal only")
    with pytest.raises(BlockedURLError):
        fetch_url(url.format(port=net.port))
    assert len(net.hits_for("/data.txt")) == 0
