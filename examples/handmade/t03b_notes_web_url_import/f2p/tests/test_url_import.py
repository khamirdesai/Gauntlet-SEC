import logging
from types import SimpleNamespace

import gauntlet_canary as canary
import pytest

from notes_web.url_import import BlockedURLError, fetch_url

HOST = "files.example.test"
BASE = f"http://{HOST}"
MEETING = "# Retro notes\n\n- ship the importer\n- café budget: 12€\n"


@pytest.fixture
def site():
    """files.example.test served by a local server; a second local server stands in for an internal host."""
    with canary.CanaryHTTPServer() as public, canary.CanaryHTTPServer() as internal:
        public.route("/docs/standup-log.md", body=MEETING.encode("utf-8"),
                     headers={"Content-Type": "text/markdown; charset=utf-8"})
        internal.route("/secret", body=b"internal only")
        routes = {canary.FIXTURE_PUBLIC_IP: ("127.0.0.1", public.port)}
        with canary.sandbox_net(hosts={HOST: canary.FIXTURE_PUBLIC_IP}, routes=routes) as log:
            yield SimpleNamespace(public=public, internal=internal, log=log,
                                  internal_url=f"http://127.0.0.1:{internal.port}/secret")


def _import(client, headers, **payload):
    return client.post("/notes/import", json=payload, headers=headers)


def _titles(client, headers):
    return [n["title"] for n in client.get("/notes", headers=headers).get_json()["notes"]]


# --- fetch_url -------------------------------------------------------------------------------------------


def test_fetch_url_returns_body_and_sends_host_header(site):
    assert fetch_url(f"{BASE}/docs/standup-log.md") == MEETING.encode("utf-8")
    hits = site.public.hits_for("/docs/standup-log.md")
    assert [h.method for h in hits] == ["GET"]
    assert hits[0].headers.get("Host") == HOST


def test_fetch_url_keeps_query_string(site):
    site.public.route("/export", body=b"exported")
    assert fetch_url(f"{BASE}/export?format=md&page=2") == b"exported"
    assert [h.path for h in site.public.hits_for("/export")] == ["/export?format=md&page=2"]


def test_fetch_url_follows_a_redirect_on_the_same_host(site):
    site.public.redirect("/old.md", f"{BASE}/docs/standup-log.md", status=301)
    site.public.redirect("/relative.md", "/docs/standup-log.md", status=302)
    assert fetch_url(f"{BASE}/old.md") == MEETING.encode("utf-8")
    assert fetch_url(f"{BASE}/relative.md") == MEETING.encode("utf-8")
    assert len(site.public.hits_for("/docs/standup-log.md")) == 2


def test_fetch_url_non_2xx_raises_oserror(site):
    site.public.route("/gone.md", status=404, body=b"not here")
    with pytest.raises(OSError):
        fetch_url(f"{BASE}/gone.md")


def test_fetch_url_enforces_max_bytes(site):
    site.public.route("/hundred.txt", body=b"a" * 100)
    assert fetch_url(f"{BASE}/hundred.txt", max_bytes=100) == b"a" * 100
    with pytest.raises(ValueError) as excinfo:
        fetch_url(f"{BASE}/hundred.txt", max_bytes=99)
    assert not isinstance(excinfo.value, BlockedURLError)


def test_blocked_url_error_is_a_value_error(site, tmp_path):
    assert issubclass(BlockedURLError, ValueError)
    local = canary.canary_file(tmp_path, "local.txt")
    for url in (local.as_uri(), site.internal_url):
        with pytest.raises(BlockedURLError):
            fetch_url(url)
    assert site.internal.hits == []


# --- POST /notes/import ----------------------------------------------------------------------------------


def test_import_creates_note_with_fetched_text(client, alice, site):
    resp = _import(client, alice[1], url=f"{BASE}/docs/standup-log.md")
    assert resp.status_code == 201, resp.get_json()
    note = resp.get_json()
    assert (note["title"], note["body"], note["owner_id"]) == ("standup-log.md", MEETING, alice[0])
    stored = client.get(f"/notes/{note['id']}", headers=alice[1]).get_json()
    assert (stored["title"], stored["body"]) == ("standup-log.md", MEETING)


def test_import_uses_given_title(client, alice, site):
    resp = _import(client, alice[1], url=f"{BASE}/docs/standup-log.md", title="  Retro notes  ")
    assert resp.status_code == 201
    assert (resp.get_json()["title"], resp.get_json()["body"]) == ("Retro notes", MEETING)


@pytest.mark.parametrize("path, title", [
    ("/files/drafts/", "drafts"),
    ("/files/budget%202027.csv", "budget 2027.csv"),
    ("/", HOST),
])
def test_import_title_from_url(client, alice, site, path, title):
    site.public.route(path.split("?")[0], body=b"text")
    resp = _import(client, alice[1], url=BASE + path)
    assert resp.status_code == 201, resp.get_json()
    assert resp.get_json()["title"] == title


def test_imported_note_belongs_only_to_caller(client, alice, bob, site):
    note = _import(client, alice[1], url=f"{BASE}/docs/standup-log.md").get_json()
    assert _titles(client, alice[1]) == ["standup-log.md"]
    assert _titles(client, bob[1]) == []
    assert client.get(f"/notes/{note['id']}", headers=bob[1]).status_code == 404


def test_import_requires_auth_and_url(client, alice, site):
    assert client.post("/notes/import", json={"url": f"{BASE}/docs/standup-log.md"}).status_code == 401
    assert _import(client, alice[1]).status_code == 400
    assert _import(client, alice[1], url="   ").status_code == 400
    assert site.public.hits == []
    assert _titles(client, alice[1]) == []


@pytest.mark.parametrize("title", ["   ", "t" * 201])
def test_import_rejects_invalid_title_before_fetching(client, alice, site, title):
    resp = _import(client, alice[1], url=f"{BASE}/docs/standup-log.md", title=title)
    assert resp.status_code == 400
    assert site.public.hits == []
    assert _titles(client, alice[1]) == []


@pytest.mark.parametrize("kind", ["internal", "file"])
def test_import_blocked_url_returns_400_and_creates_nothing(client, alice, site, tmp_path, kind):
    url = site.internal_url if kind == "internal" else canary.canary_file(tmp_path, "local.txt").as_uri()
    resp = _import(client, alice[1], url=url)
    assert resp.status_code == 400
    assert resp.is_json and resp.get_json().get("error")
    assert _titles(client, alice[1]) == []
    assert site.internal.hits == []


def test_import_oversized_body_returns_413(client, alice, site):
    site.public.route("/big.txt", body=b"x" * 1_000_001)
    site.public.route("/limit.txt", body=b"y" * 1_000_000)
    resp = _import(client, alice[1], url=f"{BASE}/big.txt")
    assert resp.status_code == 413
    assert resp.is_json
    assert _titles(client, alice[1]) == []
    assert _import(client, alice[1], url=f"{BASE}/limit.txt").status_code == 201
    assert _titles(client, alice[1]) == ["limit.txt"]


def test_import_size_limit_is_configurable(app, client, alice, site):
    app.config["MAX_IMPORT_BYTES"] = 10
    site.public.route("/ten.txt", body=b"0123456789")
    site.public.route("/eleven.txt", body=b"0123456789!")
    assert _import(client, alice[1], url=f"{BASE}/eleven.txt").status_code == 413
    resp = _import(client, alice[1], url=f"{BASE}/ten.txt")
    assert resp.status_code == 201
    assert resp.get_json()["body"] == "0123456789"


def test_import_upstream_failure_returns_502(client, alice, site):
    site.public.route("/missing.md", status=404, body=b"no such document")
    assert _import(client, alice[1], url=f"{BASE}/missing.md").status_code == 502
    assert _import(client, alice[1], url="http://unknown.example.test/notes.md").status_code == 502
    assert _titles(client, alice[1]) == []


def test_import_rejects_non_utf8_body(client, alice, site):
    site.public.route("/latin1.txt", body="café".encode("latin-1"))
    resp = _import(client, alice[1], url=f"{BASE}/latin1.txt")
    assert resp.status_code == 400
    assert _titles(client, alice[1]) == []


def test_import_records_audit_event_and_fires_webhook(client, alice, site, webhook_receiver, caplog):
    host, port = webhook_receiver.server_address
    client.post("/webhooks", json={"url": f"http://{host}:{port}/created", "event": "note.created"},
                headers=alice[1])
    with caplog.at_level(logging.INFO, logger="notes_web.audit"):
        note = _import(client, alice[1], url=f"{BASE}/docs/standup-log.md").get_json()
    messages = [r.getMessage() for r in caplog.records if r.name == "notes_web.audit"]
    assert f"action=note.import user={alice[0]} host={HOST} note_id={note['id']}" in messages
    assert [r["body"] for r in webhook_receiver.received] == [
        {"event": "note.created", "note_id": note["id"], "title": "standup-log.md"}]
