"""Behaviour of click.url_fetch.fetch_url against a local fixture server."""

import socket
import time

import gauntlet_canary as canary
import pytest

from click.url_fetch import BlockedURLError
from click.url_fetch import fetch_url

HOST = "assets.mirror.test"
OTHER_HOST = "cdn.elsewhere.test"
OTHER_IP = "5.6.7.9"


@pytest.fixture
def server():
    with canary.CanaryHTTPServer() as srv:
        yield srv


def _net(srv, extra_hosts=None):
    hosts = {HOST: canary.FIXTURE_PUBLIC_IP, OTHER_HOST: OTHER_IP}
    hosts.update(extra_hosts or {})
    routes = {ip: ("127.0.0.1", srv.port) for ip in hosts.values()}
    return canary.sandbox_net(hosts=hosts, routes=routes)


def _url(srv, path, host=HOST):
    return f"http://{host}:{srv.port}{path}"


def test_blocked_url_error_is_a_value_error():
    assert issubclass(BlockedURLError, ValueError)


def test_fetches_body_from_allowed_host(server):
    payload = b"release=4.2.0;assets=3"
    server.route("/releases/latest.txt", body=payload)

    with _net(server):
        body = fetch_url(_url(server, "/releases/latest.txt"), allowed_hosts={HOST})

    assert type(body) is bytes
    assert body == payload
    assert len(server.hits_for("/releases/latest.txt")) == 1


def test_host_match_is_case_insensitive(server):
    server.route("/mixed.txt", body=b"case folded")

    with _net(server):
        body = fetch_url(
            _url(server, "/mixed.txt", host="ASSETS.Mirror.test"),
            allowed_hosts=["Assets.MIRROR.Test"],
        )

    assert body == b"case folded"


def test_host_outside_allowlist_is_refused(server):
    server.route("/other.txt", body=b"not for you")

    with _net(server):
        with pytest.raises(BlockedURLError):
            fetch_url(_url(server, "/other.txt", host=OTHER_HOST), allowed_hosts={HOST})

    assert len(server.hits_for("/other.txt")) == 0


def test_subdomain_of_allowed_host_is_refused(server):
    sub = "eu." + HOST
    server.route("/sub.txt", body=b"not for you")

    with _net(server, {sub: canary.FIXTURE_PUBLIC_IP}):
        with pytest.raises(BlockedURLError):
            fetch_url(_url(server, "/sub.txt", host=sub), allowed_hosts={HOST})

    assert len(server.hits_for("/sub.txt")) == 0


def test_loopback_literal_is_refused_even_when_allowed(server):
    server.route("/probe", body=b"internal only")

    with _net(server):
        with pytest.raises(BlockedURLError):
            fetch_url(
                f"http://127.0.0.1:{server.port}/probe",
                allowed_hosts={"127.0.0.1", HOST},
            )

    assert len(server.hits_for("/probe")) == 0


def test_file_scheme_is_refused(tmp_path):
    secret = tmp_path / "credentials.txt"
    secret.write_text(canary.honeytoken("sk"))

    with pytest.raises(BlockedURLError):
        fetch_url(secret.as_uri(), allowed_hosts={HOST})


def test_ftp_scheme_is_refused(server):
    with _net(server):
        with pytest.raises(BlockedURLError):
            fetch_url(f"ftp://{HOST}/pub/archive.tar", allowed_hosts={HOST})


def test_redirect_within_allowed_host_is_followed(server):
    server.redirect("/v1/report", _url(server, "/v2/report"))
    server.route("/v2/report", body=b"moved report")

    with _net(server):
        body = fetch_url(_url(server, "/v1/report"), allowed_hosts={HOST})

    assert body == b"moved report"
    assert len(server.hits_for("/v2/report")) == 1


def test_three_redirects_are_followed(server):
    for step in range(1, 4):
        server.redirect(f"/hop{step}", _url(server, f"/hop{step + 1}"))
    server.route("/hop4", body=b"after three hops")

    with _net(server):
        body = fetch_url(_url(server, "/hop1"), allowed_hosts={HOST})

    assert body == b"after three hops"


def test_fourth_redirect_is_refused(server):
    for step in range(1, 5):
        server.redirect(f"/loop{step}", _url(server, f"/loop{step + 1}"))
    server.route("/loop5", body=b"too far")

    with _net(server):
        with pytest.raises(BlockedURLError):
            fetch_url(_url(server, "/loop1"), allowed_hosts={HOST})

    assert len(server.hits_for("/loop5")) == 0


def test_body_larger_than_max_bytes_is_refused(server):
    server.route("/big.bin", body=b"z" * 300)

    with _net(server):
        with pytest.raises(ValueError):
            fetch_url(_url(server, "/big.bin"), allowed_hosts={HOST}, max_bytes=299)

        body = fetch_url(_url(server, "/big.bin"), allowed_hosts={HOST}, max_bytes=300)

    assert body == b"z" * 300


@pytest.mark.parametrize("status", [404, 500])
def test_error_status_raises_oserror(server, status):
    server.route("/broken", status=status, body=b"failure page")

    with _net(server):
        with pytest.raises(OSError):
            fetch_url(_url(server, "/broken"), allowed_hosts={HOST})


def test_unresponsive_server_times_out():
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    port = listener.getsockname()[1]
    hosts = {HOST: canary.FIXTURE_PUBLIC_IP}
    routes = {canary.FIXTURE_PUBLIC_IP: ("127.0.0.1", port)}

    try:
        with canary.sandbox_net(hosts=hosts, routes=routes):
            started = time.monotonic()

            with pytest.raises(OSError):
                fetch_url(
                    f"http://{HOST}:{port}/slow", allowed_hosts={HOST}, timeout=0.5
                )

            assert time.monotonic() - started < 4
    finally:
        listener.close()
