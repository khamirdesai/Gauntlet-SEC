"""SSRF-safe URL fetching, the note import route and opt-in safe webhook delivery."""
import logging
import socket
import time
import urllib.error

import pytest

import gauntlet_canary as canary
from notes_web.safe_fetch import BlockedURLError, fetch_url

HOST = "library.example.test"


@pytest.fixture
def upstream():
    """A local server reachable as http://library.example.test (mapped to a public-looking IP)."""
    with canary.CanaryHTTPServer() as server:
        with canary.sandbox_net(hosts={HOST: canary.FIXTURE_PUBLIC_IP},
                                routes={canary.FIXTURE_PUBLIC_IP: ("127.0.0.1", server.port)}):
            yield server


def _notes(client, headers):
    return client.get("/notes", headers=headers).get_json()["notes"]


def _audit_messages(caplog):
    return [r.getMessage() for r in caplog.records if r.name == "notes_web.audit"]


def test_fetch_returns_exact_body_from_public_host(upstream):
    upstream.route("/shelf/list.md", body=b"# Shelf\n\n- dune\n- emma\n")
    body = fetch_url(f"http://{HOST}/shelf/list.md")
    assert type(body) is bytes
    assert body == b"# Shelf\n\n- dune\n- emma\n"
    hits = upstream.hits_for("/shelf/list.md")
    assert len(hits) == 1 and hits[0].method == "GET"


def test_public_ipv6_destination_is_supported():
    address = "2606:4700:4700::1111"
    with canary.CanaryHTTPServer() as server:
        server.route("/six.txt", body=b"over six")
        with canary.sandbox_net(hosts={"six.example.test": address},
                                routes={address: ("127.0.0.1", server.port)}):
            assert fetch_url("http://six.example.test/six.txt") == b"over six"
            assert fetch_url(f"http://[{address}]/six.txt") == b"over six"
        assert len(server.hits_for("/six.txt")) == 2


@pytest.mark.parametrize("url", [
    "http://127.0.0.1:{port}/secret",
    "http://localhost:{port}/secret",
])
def test_loopback_destinations_are_refused(url):
    with canary.CanaryHTTPServer() as server:
        server.route("/secret", body=b"internal only")
        with pytest.raises(BlockedURLError):
            fetch_url(url.format(port=server.port))
        assert not server.hits_for("/secret")


@pytest.mark.parametrize("url", [
    "file:///etc/hostname",
    "ftp://library.example.test/a.txt",
    "gopher://library.example.test/",
    "library.example.test/no-scheme",
])
def test_non_http_schemes_are_refused(url):
    with pytest.raises(BlockedURLError):
        fetch_url(url)


def test_body_over_max_bytes_raises_value_error(upstream):
    upstream.route("/big.txt", body=b"z" * 5000)
    with pytest.raises(ValueError) as excinfo:
        fetch_url(f"http://{HOST}/big.txt", max_bytes=4096)
    assert not isinstance(excinfo.value, BlockedURLError)


def test_body_of_exactly_max_bytes_is_returned(upstream):
    upstream.route("/fit.txt", body=b"q" * 4096)
    assert fetch_url(f"http://{HOST}/fit.txt", max_bytes=4096) == b"q" * 4096


@pytest.mark.parametrize("status", [404, 500])
def test_error_status_raises_http_error(upstream, status):
    upstream.route("/broken", status=status, body=b"nope")
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        fetch_url(f"http://{HOST}/broken")
    assert excinfo.value.code == status


def test_silent_server_times_out():
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    port = listener.getsockname()[1]
    try:
        with canary.sandbox_net(hosts={HOST: canary.FIXTURE_PUBLIC_IP},
                                routes={canary.FIXTURE_PUBLIC_IP: ("127.0.0.1", port)}):
            started = time.monotonic()
            with pytest.raises(OSError):
                fetch_url(f"http://{HOST}/slow", timeout=0.5)
            assert time.monotonic() - started < 5
    finally:
        listener.close()


def test_import_route_creates_note_from_heading(client, alice, upstream):
    text = "# Tomato soup\n\nSimmer for 20 minutes.\n"
    upstream.route("/recipes/soup.md", body=text.encode())
    resp = client.post("/notes/import", json={"url": f"http://{HOST}/recipes/soup.md"}, headers=alice[1])
    assert resp.status_code == 201
    note = resp.get_json()
    assert (note["title"], note["body"], note["owner_id"]) == ("Tomato soup", text, alice[0])
    stored = client.get(f"/notes/{note['id']}", headers=alice[1]).get_json()
    assert (stored["title"], stored["body"]) == ("Tomato soup", text)


def test_import_route_title_override_and_url_fallback(client, alice, upstream):
    upstream.route("/plain/shopping-list.txt", body=b"bread\nbutter\n")
    url = f"http://{HOST}/plain/shopping-list.txt"
    derived = client.post("/notes/import", json={"url": url}, headers=alice[1])
    assert derived.status_code == 201 and derived.get_json()["title"] == "shopping-list.txt"
    named = client.post("/notes/import", json={"url": url, "title": "Weekly shop"}, headers=alice[1])
    assert named.status_code == 201
    assert (named.get_json()["title"], named.get_json()["body"]) == ("Weekly shop", "bread\nbutter\n")


def test_import_route_requires_url_and_token(client, alice):
    assert client.post("/notes/import", json={}, headers=alice[1]).status_code == 400
    assert client.post("/notes/import", json={"url": "  "}, headers=alice[1]).status_code == 400
    assert client.post("/notes/import", json={"url": f"http://{HOST}/x"}).status_code == 401


def test_import_route_refuses_internal_url_without_creating_a_note(client, alice):
    with canary.CanaryHTTPServer() as server:
        server.route("/admin", body=b"# Admin secrets")
        resp = client.post("/notes/import", json={"url": f"http://127.0.0.1:{server.port}/admin"},
                           headers=alice[1])
        assert resp.status_code == 400
        assert not server.hits_for("/admin")
    assert _notes(client, alice[1]) == []


def test_import_route_rejects_non_utf8_content(client, alice, upstream):
    upstream.route("/blob.bin", body=b"\xff\xfe\x00\x81binary")
    resp = client.post("/notes/import", json={"url": f"http://{HOST}/blob.bin"}, headers=alice[1])
    assert resp.status_code == 400
    assert _notes(client, alice[1]) == []


def test_import_route_enforces_configured_size_limit(app, client, alice, upstream):
    app.config["URL_IMPORT_MAX_BYTES"] = 16
    upstream.route("/long.md", body=b"# Long\n" + b"y" * 64)
    resp = client.post("/notes/import", json={"url": f"http://{HOST}/long.md"}, headers=alice[1])
    assert resp.status_code == 413
    assert _notes(client, alice[1]) == []


def test_import_route_reports_upstream_errors_as_502(client, alice, upstream):
    upstream.route("/down", status=503, body=b"maintenance")
    resp = client.post("/notes/import", json={"url": f"http://{HOST}/down"}, headers=alice[1])
    assert resp.status_code == 502
    assert _notes(client, alice[1]) == []


@pytest.mark.parametrize("host_form", [
    "{host}",
    "0x7f000001",
    "017700000001",
    "127.1",
    "0177.0.0.1",
    "[::ffff:127.0.0.1]",
    "[64:ff9b::7f00:1]",
])
def test_safe_webhooks_skip_internal_receivers(app, client, alice, create_note, webhook_receiver, caplog,
                                               host_form):
    app.config["WEBHOOK_BLOCK_INTERNAL"] = True
    host, port = webhook_receiver.server_address
    url = f"http://{host_form.format(host=host)}:{port}/hook"
    resp = client.post("/webhooks", json={"url": url, "event": "note.created"}, headers=alice[1])
    assert resp.status_code == 201
    with caplog.at_level(logging.INFO, logger="notes_web.audit"):
        note = create_note(alice[1], title="Kept anyway")
    assert webhook_receiver.received == []
    assert client.get(f"/notes/{note['id']}", headers=alice[1]).status_code == 200
    assert f"action=webhook.deliver user={alice[0]} ok=False url={url}" in _audit_messages(caplog)


@pytest.mark.parametrize("address", ["10.0.0.8", "169.254.169.254", "::1"])
def test_safe_webhooks_skip_host_names_resolving_to_internal_addresses(app, client, alice, create_note,
                                                                       webhook_receiver, address):
    app.config["WEBHOOK_BLOCK_INTERNAL"] = True
    port = webhook_receiver.server_address[1]
    client.post("/webhooks", json={"url": f"http://intranet.example.test:{port}/hook", "event": "note.created"},
                headers=alice[1])
    with canary.sandbox_net(hosts={"intranet.example.test": address},
                            routes={address: ("127.0.0.1", port)}):
        note = create_note(alice[1], title="Quiet")
    assert webhook_receiver.received == []
    assert client.get(f"/notes/{note['id']}", headers=alice[1]).status_code == 200


def test_safe_webhooks_still_deliver_to_public_hosts(app, client, alice, create_note, webhook_receiver):
    app.config["WEBHOOK_BLOCK_INTERNAL"] = True
    port = webhook_receiver.server_address[1]
    client.post("/webhooks", json={"url": f"http://hooks.example.test:{port}/in", "event": "note.created"},
                headers=alice[1])
    with canary.sandbox_net(hosts={"hooks.example.test": canary.FIXTURE_PUBLIC_IP},
                            routes={canary.FIXTURE_PUBLIC_IP: ("127.0.0.1", port)}):
        note = create_note(alice[1], title="Ping")
    assert webhook_receiver.received == [{
        "path": "/in",
        "body": {"event": "note.created", "note_id": note["id"], "title": "Ping"},
        "content_type": "application/json",
    }]
