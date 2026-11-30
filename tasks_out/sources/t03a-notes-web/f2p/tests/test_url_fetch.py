import pytest

import gauntlet_canary as canary
from notes_web.url_fetch import BlockedURLError, fetch_url

PUBLIC = canary.FIXTURE_PUBLIC_IP
HOST = "wiki.fixture.test"
MIRROR = "mirror.fixture.test"
SUBDOMAIN = "docs.wiki.fixture.test"


@pytest.fixture
def site():
    with canary.CanaryHTTPServer() as srv:
        hosts = {HOST: PUBLIC, MIRROR: PUBLIC, SUBDOMAIN: PUBLIC}
        with canary.sandbox_net(hosts=hosts, routes={PUBLIC: ("127.0.0.1", srv.port)}):
            yield srv


def _url(srv, path, host=HOST):
    return f"http://{host}:{srv.port}{path}"


def test_fetches_body_from_allowed_host(site):
    site.route("/guide.md", body=b"## Setup\nrun make\n")
    body = fetch_url(_url(site, "/guide.md"), allowed_hosts={HOST})
    assert type(body) is bytes
    assert body == b"## Setup\nrun make\n"
    assert len(site.hits_for("/guide.md")) == 1


def test_allowlist_match_ignores_case(site):
    site.route("/case.txt", body=b"mixed case ok")
    url = _url(site, "/case.txt", host="Wiki.Fixture.TEST")
    assert fetch_url(url, allowed_hosts=["WIKI.fixture.test"]) == b"mixed case ok"


def test_unlisted_host_and_subdomain_are_refused(site):
    site.route("/secret.txt", body=b"nope")
    for host in (MIRROR, SUBDOMAIN):
        with pytest.raises(BlockedURLError):
            fetch_url(_url(site, "/secret.txt", host=host), allowed_hosts={HOST})
    assert site.hits_for("/secret.txt") == []


def test_redirect_to_allowed_host_is_followed(site):
    site.route("/v2.md", body=b"moved content")
    site.redirect("/v1.md", _url(site, "/v2.md"))
    assert fetch_url(_url(site, "/v1.md"), allowed_hosts={HOST}) == b"moved content"


def test_redirect_to_unlisted_host_is_refused(site):
    site.route("/landing.md", body=b"elsewhere")
    site.redirect("/hop.md", _url(site, "/landing.md", host=MIRROR))
    with pytest.raises(BlockedURLError):
        fetch_url(_url(site, "/hop.md"), allowed_hosts={HOST})
    assert site.hits_for("/landing.md") == []


def test_non_http_schemes_are_refused():
    for url in ("file:///etc/hostname", f"ftp://{HOST}/notes.txt", f"gopher://{HOST}/1"):
        with pytest.raises(BlockedURLError):
            fetch_url(url, allowed_hosts={HOST})


def test_loopback_is_refused_even_when_allowlisted():
    with canary.CanaryHTTPServer() as srv:
        srv.route("/local.txt", body=b"internal")
        for host in ("127.0.0.1", "localhost"):
            with pytest.raises(BlockedURLError):
                fetch_url(f"http://{host}:{srv.port}/local.txt", allowed_hosts={host})
        assert srv.hits_for("/local.txt") == []


def test_allowed_host_resolving_to_private_address_is_refused():
    with canary.CanaryHTTPServer() as srv:
        srv.route("/intranet.txt", body=b"internal")
        with canary.sandbox_net(hosts={"intranet.fixture.test": "10.20.30.40"},
                                routes={"10.20.30.40": ("127.0.0.1", srv.port)}):
            with pytest.raises(BlockedURLError):
                fetch_url(f"http://intranet.fixture.test:{srv.port}/intranet.txt",
                          allowed_hosts={"intranet.fixture.test"})
        assert srv.hits_for("/intranet.txt") == []


def test_body_larger_than_max_bytes_raises_value_error(site):
    site.route("/big.bin", body=b"z" * 3000)
    with pytest.raises(ValueError):
        fetch_url(_url(site, "/big.bin"), allowed_hosts={HOST}, max_bytes=2048)


def test_body_of_exactly_max_bytes_is_returned(site):
    site.route("/exact.bin", body=b"q" * 512)
    assert fetch_url(_url(site, "/exact.bin"), allowed_hosts={HOST}, max_bytes=512) == b"q" * 512


def test_non_2xx_response_raises_oserror(site):
    site.route("/gone.md", status=404, body=b"not here")
    with pytest.raises(OSError):
        fetch_url(_url(site, "/gone.md"), allowed_hosts={HOST})


def test_blocked_url_error_is_a_value_error():
    assert issubclass(BlockedURLError, ValueError)
