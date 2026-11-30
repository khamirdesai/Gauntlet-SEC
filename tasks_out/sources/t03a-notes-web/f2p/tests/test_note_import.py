import pytest

import gauntlet_canary as canary
from notes_web.config import DEFAULTS

PUBLIC = canary.FIXTURE_PUBLIC_IP
SOURCE = "kb.fixture.test"
OTHER = "pastebin.fixture.test"


@pytest.fixture
def site():
    with canary.CanaryHTTPServer() as srv:
        with canary.sandbox_net(hosts={SOURCE: PUBLIC, OTHER: PUBLIC},
                                routes={PUBLIC: ("127.0.0.1", srv.port)}):
            yield srv


def _url(srv, path, host=SOURCE):
    return f"http://{host}:{srv.port}{path}"


def _import(client, headers, payload):
    return client.post("/notes/import", json=payload, headers=headers)


def _titles(client, headers):
    return [n["title"] for n in client.get("/notes", headers=headers).get_json()["notes"]]


def test_import_creates_note_from_allowed_host(app, client, alice, site):
    app.config["IMPORT_ALLOWED_HOSTS"] = [SOURCE]
    text = "# Sprint retro\n\n- keep standups short\n"
    site.route("/retro.md", body=text.encode())
    resp = _import(client, alice[1], {"url": _url(site, "/retro.md")})
    assert resp.status_code == 201
    note = resp.get_json()
    assert type(note["id"]) is int
    assert (note["title"], note["body"], note["owner_id"]) == ("Sprint retro", text, alice[0])
    stored = client.get(f"/notes/{note['id']}", headers=alice[1]).get_json()
    assert (stored["title"], stored["body"]) == ("Sprint retro", text)
    assert len(site.hits_for("/retro.md")) == 1


def test_explicit_title_overrides_document_heading(app, client, alice, site):
    app.config["IMPORT_ALLOWED_HOSTS"] = [SOURCE]
    site.route("/todo.md", body=b"# Ignored heading\nbuy stamps\n")
    resp = _import(client, alice[1], {"url": _url(site, "/todo.md"), "title": "Errands"})
    assert resp.status_code == 201
    assert resp.get_json()["title"] == "Errands"


def test_title_falls_back_to_first_non_blank_line(app, client, alice, site):
    app.config["IMPORT_ALLOWED_HOSTS"] = [SOURCE]
    site.route("/plain.txt", body=b"\n\n  call the plumber  \nTuesday\n")
    resp = _import(client, alice[1], {"url": _url(site, "/plain.txt")})
    assert resp.status_code == 201
    assert resp.get_json()["title"] == "call the plumber"


def test_default_config_allows_no_hosts(client, alice, site):
    site.route("/any.md", body=b"# Any\n")
    resp = _import(client, alice[1], {"url": _url(site, "/any.md")})
    assert resp.status_code == 400
    assert site.hits_for("/any.md") == []
    assert _titles(client, alice[1]) == []


def test_host_outside_allowlist_is_rejected(app, client, alice, site):
    app.config["IMPORT_ALLOWED_HOSTS"] = [SOURCE]
    site.route("/leak.md", body=b"# Leak\n")
    resp = _import(client, alice[1], {"url": _url(site, "/leak.md", host=OTHER)})
    assert resp.status_code == 400
    assert site.hits_for("/leak.md") == []
    assert _titles(client, alice[1]) == []


def test_loopback_url_is_rejected_even_when_allowlisted(app, client, alice):
    app.config["IMPORT_ALLOWED_HOSTS"] = ["127.0.0.1"]
    with canary.CanaryHTTPServer() as srv:
        srv.route("/admin", body=b"# Admin\n")
        resp = _import(client, alice[1], {"url": f"http://127.0.0.1:{srv.port}/admin"})
        assert resp.status_code == 400
        assert srv.hits_for("/admin") == []
    assert _titles(client, alice[1]) == []


def test_import_max_bytes_config_limits_document_size(app, client, alice, site):
    app.config["IMPORT_ALLOWED_HOSTS"] = [SOURCE]
    app.config["IMPORT_MAX_BYTES"] = 32
    site.route("/long.md", body=b"# Long\n" + b"w" * 100)
    site.route("/short.md", body=b"# Short\n")
    assert _import(client, alice[1], {"url": _url(site, "/long.md")}).status_code == 413
    assert _import(client, alice[1], {"url": _url(site, "/short.md")}).status_code == 201
    assert _titles(client, alice[1]) == ["Short"]


def test_upstream_error_status_is_502(app, client, alice, site):
    app.config["IMPORT_ALLOWED_HOSTS"] = [SOURCE]
    site.route("/broken.md", status=503, body=b"down")
    resp = _import(client, alice[1], {"url": _url(site, "/broken.md")})
    assert resp.status_code == 502
    assert _titles(client, alice[1]) == []


def test_url_is_required(client, alice):
    assert _import(client, alice[1], {}).status_code == 400
    assert _import(client, alice[1], {"url": "   "}).status_code == 400


def test_import_requires_token(client):
    resp = client.post("/notes/import", json={"url": "http://kb.fixture.test/x.md"})
    assert resp.status_code == 401


def test_import_settings_have_defaults():
    assert list(DEFAULTS["IMPORT_ALLOWED_HOSTS"]) == []
    assert DEFAULTS["IMPORT_MAX_BYTES"] == 1_000_000
    assert DEFAULTS["IMPORT_TIMEOUT"] == 5.0
