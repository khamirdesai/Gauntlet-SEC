import pytest

import gauntlet_canary as canary

NAME = "wiki.fixture.test"
PUBLIC = canary.FIXTURE_PUBLIC_IP


def _sandbox(port, extra_hosts=None):
    hosts = {NAME: PUBLIC, **(extra_hosts or {})}
    return canary.sandbox_net(hosts=hosts, routes={ip: ("127.0.0.1", port) for ip in set(hosts.values())})


@pytest.fixture
def importing(app):
    app.config["URL_IMPORT_ALLOWED_HOSTS"] = [NAME]
    return app


def _titles(client, headers):
    return [n["title"] for n in client.get("/notes", headers=headers).get_json()["notes"]]


def _import(client, headers, srv, payload, extra_hosts=None):
    with _sandbox(srv.port, extra_hosts):
        return client.post("/notes/import", json=payload, headers=headers)


def test_import_creates_note_titled_from_heading(client, alice, importing):
    text = b"intro line\n# Standup Notes\n\n- deploy friday\n"
    with canary.CanaryHTTPServer() as srv:
        srv.route("/pages/standup.md", body=text)
        resp = _import(client, alice[1], srv, {"url": f"http://{NAME}/pages/standup.md"})
    assert resp.status_code == 201, resp.get_json()
    note = resp.get_json()
    assert (note["title"], note["body"], note["owner_id"]) == ("Standup Notes", text.decode(), alice[0])
    stored = client.get(f"/notes/{note['id']}", headers=alice[1]).get_json()
    assert stored["body"] == "intro line\n# Standup Notes\n\n- deploy friday\n"
    assert _titles(client, alice[1]) == ["Standup Notes"]


def test_import_uses_explicit_title(client, alice, importing):
    with canary.CanaryHTTPServer() as srv:
        srv.route("/pages/goals.md", body=b"# Ignored Heading\n\nbody text\n")
        resp = _import(client, alice[1], srv, {"url": f"http://{NAME}/pages/goals.md", "title": "Quarterly Goals"})
    assert resp.status_code == 201, resp.get_json()
    assert resp.get_json()["title"] == "Quarterly Goals"
    assert resp.get_json()["body"] == "# Ignored Heading\n\nbody text\n"


def test_import_title_falls_back_to_last_path_segment(client, alice, importing):
    with canary.CanaryHTTPServer() as srv:
        srv.route("/files/budget-2027.txt", body=b"rent 900\nfood 300\n")
        resp = _import(client, alice[1], srv, {"url": f"http://{NAME}/files/budget-2027.txt"})
    assert resp.status_code == 201, resp.get_json()
    assert (resp.get_json()["title"], resp.get_json()["body"]) == ("budget-2027.txt", "rent 900\nfood 300\n")


def test_import_refused_when_no_hosts_configured(client, alice):
    with canary.CanaryHTTPServer() as srv:
        srv.route("/pages/a.md", body=b"# A\n")
        resp = _import(client, alice[1], srv, {"url": f"http://{NAME}/pages/a.md"})
        assert srv.hits_for("/pages/a.md") == []
    assert resp.status_code == 400
    assert _titles(client, alice[1]) == []


@pytest.mark.parametrize("url", ["http://metadata.fixture.test/latest/meta-data/",
                                 "http://127.0.0.1:{port}/pages/a.md",
                                 "file:///etc/passwd"])
def test_import_of_blocked_url_is_400_and_creates_nothing(client, alice, importing, url):
    importing.config["URL_IMPORT_ALLOWED_HOSTS"] = [NAME, "metadata.fixture.test", "127.0.0.1"]
    with canary.CanaryHTTPServer() as srv:
        srv.route("/pages/a.md", body=b"# A\n")
        srv.route("/latest/meta-data/", body=canary.honeytoken("sk").encode())
        resp = _import(client, alice[1], srv, {"url": url.format(port=srv.port)},
                       {"metadata.fixture.test": "169.254.169.254"})
        assert srv.hits_for("/pages/a.md") == []
        assert srv.hits_for("/latest/meta-data/") == []
    assert resp.status_code == 400
    assert resp.get_json()["error"] == "Bad Request"
    assert _titles(client, alice[1]) == []


def test_import_too_large_is_413(client, alice, importing):
    importing.config["URL_IMPORT_MAX_BYTES"] = 32
    with canary.CanaryHTTPServer() as srv:
        srv.route("/pages/long.md", body=b"# Long\n\n" + b"y" * 100)
        resp = _import(client, alice[1], srv, {"url": f"http://{NAME}/pages/long.md"})
    assert resp.status_code == 413
    assert _titles(client, alice[1]) == []


def test_import_upstream_error_is_502(client, alice, importing):
    with canary.CanaryHTTPServer() as srv:
        srv.route("/pages/broken.md", status=503, body=b"maintenance")
        resp = _import(client, alice[1], srv, {"url": f"http://{NAME}/pages/broken.md"})
    assert resp.status_code == 502
    assert _titles(client, alice[1]) == []


def test_import_rejects_non_utf8_document(client, alice, importing):
    with canary.CanaryHTTPServer() as srv:
        srv.route("/pages/blob.bin", body=b"\xff\xfe\xfa binary")
        resp = _import(client, alice[1], srv, {"url": f"http://{NAME}/pages/blob.bin"})
    assert resp.status_code == 400
    assert _titles(client, alice[1]) == []


def test_import_requires_url_and_token(client, alice, importing):
    assert client.post("/notes/import", json={}, headers=alice[1]).status_code == 400
    assert client.post("/notes/import", json={"url": "   "}, headers=alice[1]).status_code == 400
    assert client.post("/notes/import", json={"url": f"http://{NAME}/x"}).status_code == 401
    assert _titles(client, alice[1]) == []
