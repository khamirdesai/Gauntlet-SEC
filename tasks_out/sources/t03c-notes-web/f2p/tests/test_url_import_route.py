import io
import zipfile

import pytest
from werkzeug.http import HTTP_STATUS_CODES

import gauntlet_canary as canary

HOST = "pages.fixture.test"


@pytest.fixture
def origin():
    with canary.CanaryHTTPServer() as server:
        yield server


@pytest.fixture
def net(origin):
    routes = {canary.FIXTURE_PUBLIC_IP: ("127.0.0.1", origin.port)}
    with canary.sandbox_net(hosts={HOST: canary.FIXTURE_PUBLIC_IP}, routes=routes):
        yield origin


def _import(client, headers, **payload):
    return client.post("/notes/import", json=payload, headers=headers)


def _note_titles(client, headers):
    return [n["title"] for n in client.get("/notes", headers=headers).get_json()["notes"]]


def _assert_error(resp, status):
    assert resp.status_code == status
    body = resp.get_json()
    assert body["error"] == HTTP_STATUS_CODES[status]
    assert type(body["message"]) is str


def test_import_creates_note_with_fetched_body(client, alice, net):
    text = "# Packing list\n\n- tent\n- café beans ☕\n"
    net.route("/lists/packing.md", body=text.encode("utf-8"))
    resp = _import(client, alice[1], url=f"http://{HOST}/lists/packing.md", title="Camping")
    assert resp.status_code == 201
    note = resp.get_json()
    assert (note["title"], note["body"], note["owner_id"]) == ("Camping", text, alice[0])
    stored = client.get(f"/notes/{note['id']}", headers=alice[1]).get_json()
    assert (stored["title"], stored["body"]) == ("Camping", text)


def test_import_title_defaults_to_url(client, alice, net):
    url = f"http://{HOST}/memo.txt"
    net.route("/memo.txt", body=b"call the plumber")
    resp = _import(client, alice[1], url=url)
    assert resp.status_code == 201
    assert (resp.get_json()["title"], resp.get_json()["body"]) == (url, "call the plumber")


def test_imported_note_round_trips_through_export(client, alice, net):
    net.route("/recipe.md", body=b"Mix flour\nand water\n")
    note = _import(client, alice[1], url=f"http://{HOST}/recipe.md", title="Bread Dough").get_json()
    resp = client.get("/notes/export", headers=alice[1])
    with zipfile.ZipFile(io.BytesIO(resp.data)) as zf:
        content = zf.read(f"notes/{note['id']}-bread-dough.md").decode()
    assert content == "# Bread Dough\n\nMix flour\nand water\n\n"


def test_imported_note_is_private_to_importer(client, alice, bob, net):
    net.route("/todo.txt", body=b"water plants")
    note = _import(client, alice[1], url=f"http://{HOST}/todo.txt", title="Todo").get_json()
    assert client.get(f"/notes/{note['id']}", headers=bob[1]).status_code == 404
    assert client.get(f"/notes/{note['id']}", headers=alice[1]).get_json()["owner_id"] == alice[0]


def test_default_import_config(app):
    assert app.config["URL_IMPORT_MAX_BYTES"] == 1_000_000
    assert app.config["URL_IMPORT_TIMEOUT"] == 5.0


def test_size_limit_comes_from_config(app, client, alice, net):
    net.route("/big.txt", body=b"0123456789")
    app.config["URL_IMPORT_MAX_BYTES"] = 9
    resp = _import(client, alice[1], url=f"http://{HOST}/big.txt", title="Big")
    _assert_error(resp, 413)
    assert _note_titles(client, alice[1]) == []
    app.config["URL_IMPORT_MAX_BYTES"] = 10
    assert _import(client, alice[1], url=f"http://{HOST}/big.txt", title="Big").status_code == 201
    assert _note_titles(client, alice[1]) == ["Big"]


@pytest.mark.parametrize("url", [
    "http://127.0.0.1:{port}/admin",
    "http://169.254.169.254/latest/meta-data/",
    "file:///etc/hostname",
])
def test_blocked_url_is_400_and_creates_nothing(client, alice, net, url):
    net.route("/admin", body=b"internal")
    resp = _import(client, alice[1], url=url.format(port=net.port), title="Blocked")
    _assert_error(resp, 400)
    assert len(net.hits_for("/admin")) == 0
    assert _note_titles(client, alice[1]) == []


def test_upstream_failure_is_502(client, alice, net):
    net.route("/err", status=500, body=b"boom")
    resp = _import(client, alice[1], url=f"http://{HOST}/err", title="Err")
    _assert_error(resp, 502)
    assert _note_titles(client, alice[1]) == []


def test_bad_request_payloads(client, alice, net):
    net.route("/ok.txt", body=b"fine")
    _assert_error(_import(client, alice[1]), 400)
    _assert_error(_import(client, alice[1], url="   "), 400)
    _assert_error(_import(client, alice[1], url=f"http://{HOST}/ok.txt", title="   "), 400)
    _assert_error(_import(client, alice[1], url=f"http://{HOST}/ok.txt", title="t" * 201), 400)
    assert _note_titles(client, alice[1]) == []
    assert len(net.hits_for("/ok.txt")) == 0


def test_import_requires_token(client):
    assert client.post("/notes/import", json={"url": f"http://{HOST}/ok.txt"}).status_code == 401
