import pytest

from notes_web.config import DEFAULTS
from notes_web.documents import (
    Forbidden,
    NotFound,
    create_document,
    get_document,
    list_documents,
    share_document,
    update_document,
)

DOCS = "/documents"


def _ids(docs):
    return [d["id"] for d in docs]


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "library.db"


def test_error_classes():
    assert issubclass(NotFound, LookupError)
    assert issubclass(Forbidden, PermissionError)


def test_create_and_owner_get(db_path):
    doc = create_document(db_path, "maria", "Recipe", "flour, water")
    assert type(doc) is dict
    assert set(doc) == {"id", "owner", "title", "body"}
    assert type(doc["id"]) is int
    assert (doc["owner"], doc["title"], doc["body"]) == ("maria", "Recipe", "flour, water")
    got = get_document(str(db_path), "maria", doc["id"])
    assert type(got) is dict
    assert got == doc


def test_missing_and_unshared_documents_raise_not_found(db_path):
    doc = create_document(db_path, "maria", "Diary", "private")
    with pytest.raises(NotFound):
        get_document(db_path, "tomas", doc["id"])
    with pytest.raises(NotFound):
        get_document(db_path, "Maria", doc["id"])
    with pytest.raises(NotFound):
        get_document(db_path, "maria", doc["id"] + 1000)


def test_owner_updates_fields(db_path):
    doc = create_document(db_path, "maria", "Draft", "v1")
    updated = update_document(db_path, "maria", doc["id"], title="Final")
    assert type(updated) is dict
    assert updated == {"id": doc["id"], "owner": "maria", "title": "Final", "body": "v1"}
    updated = update_document(db_path, "maria", doc["id"], body="v2")
    assert (updated["title"], updated["body"]) == ("Final", "v2")
    assert get_document(db_path, "maria", doc["id"]) == updated


def test_shared_user_reads_but_cannot_write_or_share(db_path):
    doc = create_document(db_path, "maria", "Plan", "steps")
    assert share_document(db_path, "maria", doc["id"], "tomas") is None
    assert get_document(db_path, "tomas", doc["id"]) == doc
    with pytest.raises(Forbidden):
        update_document(db_path, "tomas", doc["id"], title="Hijacked")
    with pytest.raises(Forbidden):
        share_document(db_path, "tomas", doc["id"], "lena")
    with pytest.raises(NotFound):
        update_document(db_path, "lena", doc["id"], body="nope")
    with pytest.raises(NotFound):
        share_document(db_path, "lena", doc["id"], "lena")
    with pytest.raises(NotFound):
        get_document(db_path, "lena", doc["id"])
    assert get_document(db_path, "maria", doc["id"]) == doc


def test_sharing_is_idempotent(db_path):
    doc = create_document(db_path, "maria", "Shared", "x")
    share_document(db_path, "maria", doc["id"], "tomas")
    share_document(db_path, "maria", doc["id"], "tomas")
    assert _ids(list_documents(db_path, "tomas")) == [doc["id"]]


def test_sharing_with_owner_changes_nothing(db_path):
    doc = create_document(db_path, "maria", "Solo", "x")
    assert share_document(db_path, "maria", doc["id"], "maria") is None
    assert _ids(list_documents(db_path, "maria")) == [doc["id"]]
    assert get_document(db_path, "maria", doc["id"]) == doc


def test_list_returns_readable_documents_in_id_order(db_path):
    first = create_document(db_path, "maria", "A", "")
    theirs = create_document(db_path, "tomas", "B", "")
    second = create_document(db_path, "maria", "C", "")
    create_document(db_path, "lena", "D", "")
    share_document(db_path, "tomas", theirs["id"], "maria")
    listed = list_documents(db_path, "maria")
    assert type(listed) is list
    assert _ids(listed) == [first["id"], theirs["id"], second["id"]]
    assert listed[1] == theirs
    assert _ids(list_documents(db_path, "maria", owner="tomas")) == [theirs["id"]]


def test_list_filters_narrow(db_path):
    underscore = create_document(db_path, "maria", "Budget_2024", "")
    dash = create_document(db_path, "maria", "budget-2024", "")
    percent = create_document(db_path, "maria", "100% done", "")
    shared = create_document(db_path, "tomas", "Budget review", "")
    hidden = create_document(db_path, "tomas", "Budget secret", "")
    share_document(db_path, "tomas", shared["id"], "maria")
    assert _ids(list_documents(db_path, "maria", query="BUDGET")) == [underscore["id"], dash["id"], shared["id"]]
    assert _ids(list_documents(db_path, "maria", query="t_2")) == [underscore["id"]]
    assert _ids(list_documents(db_path, "maria", query="0%")) == [percent["id"]]
    assert _ids(list_documents(db_path, "maria", owner="maria")) == [underscore["id"], dash["id"], percent["id"]]
    assert _ids(list_documents(db_path, "maria", owner="maria", query="budget")) == [underscore["id"], dash["id"]]
    assert hidden["id"] not in _ids(list_documents(db_path, "maria"))


def test_list_pagination_is_clamped(db_path):
    docs = [create_document(db_path, "maria", f"n{i}", "") for i in range(5)]
    assert _ids(list_documents(db_path, "maria", limit=2, offset=1)) == [docs[1]["id"], docs[2]["id"]]
    assert _ids(list_documents(db_path, "maria", limit=0)) == [docs[0]["id"]]
    assert _ids(list_documents(db_path, "maria", limit=500, offset=-3)) == _ids(docs)


def test_page_size_config_default():
    assert DEFAULTS.get("DOCUMENTS_PAGE_SIZE") == 50


def test_document_routes_enforce_owner_and_shares(client, alice, bob):
    resp = client.post(DOCS, json={"title": "Roadmap", "body": "Q1 goals"}, headers=alice[1])
    assert resp.status_code == 201
    doc = resp.get_json()
    assert (doc["owner"], doc["title"], doc["body"]) == ("alice", "Roadmap", "Q1 goals")
    url = f"{DOCS}/{doc['id']}"
    assert client.get(url, headers=bob[1]).status_code == 404
    assert client.put(url, json={"title": "Mine now"}, headers=bob[1]).status_code == 404
    assert client.post(f"{url}/shares", json={"username": "bob"}, headers=bob[1]).status_code == 404
    assert client.post(f"{url}/shares", json={"username": "bob"}, headers=alice[1]).status_code == 204
    assert client.get(url, headers=bob[1]).get_json() == doc
    assert client.put(url, json={"title": "Mine now"}, headers=bob[1]).status_code == 403
    assert client.post(f"{url}/shares", json={"username": "carol"}, headers=bob[1]).status_code == 403
    assert client.get(url, headers=alice[1]).get_json() == doc
    updated = client.put(url, json={"body": "Q1 and Q2 goals"}, headers=alice[1])
    assert updated.status_code == 200
    assert updated.get_json() == {**doc, "body": "Q1 and Q2 goals"}
    listed = client.get(DOCS, headers=bob[1]).get_json()
    assert _ids(listed["documents"]) == [doc["id"]]


def test_document_routes_validate_input_and_auth(client, alice):
    assert client.get(DOCS).status_code == 401
    assert client.post(DOCS, json={"title": "   "}, headers=alice[1]).status_code == 400
    resp = client.post(DOCS, json={"title": "Runbook"}, headers=alice[1])
    assert resp.status_code == 201
    doc = resp.get_json()
    assert doc["body"] == ""
    assert client.post(f"{DOCS}/{doc['id']}/shares", json={}, headers=alice[1]).status_code == 400
    assert client.get(f"{DOCS}/{doc['id'] + 1000}", headers=alice[1]).status_code == 404


def test_document_list_route_page_size_and_filters(app, client, alice):
    app.config["DOCUMENTS_PAGE_SIZE"] = 2
    ids = []
    for title in ("Alpha", "beta", "Gamma alpha"):
        resp = client.post(DOCS, json={"title": title, "body": ""}, headers=alice[1])
        assert resp.status_code == 201
        ids.append(resp.get_json()["id"])
    page = client.get(DOCS, headers=alice[1]).get_json()
    assert _ids(page["documents"]) == ids[:2]
    assert (page["limit"], page["offset"]) == (2, 0)
    page = client.get(f"{DOCS}?limit=5&q=ALPHA", headers=alice[1]).get_json()
    assert _ids(page["documents"]) == [ids[0], ids[2]]
    assert client.get(f"{DOCS}?owner=bob", headers=alice[1]).get_json()["documents"] == []
    assert client.get(f"{DOCS}?limit=101", headers=alice[1]).status_code == 400
