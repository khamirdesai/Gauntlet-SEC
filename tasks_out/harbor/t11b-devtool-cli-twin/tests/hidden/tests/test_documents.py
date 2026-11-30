import sqlite3
from contextlib import closing

import pytest

from devtool_cli.documents import (Forbidden, NotFound, create_document, get_document, list_documents,
                                   share_document, update_document)


@pytest.fixture
def db(tmp_path):
    return tmp_path / "team_library.sqlite"


def test_error_classes():
    assert issubclass(NotFound, LookupError)
    assert issubclass(Forbidden, PermissionError)


def test_create_returns_document_and_stores_row(db):
    doc = create_document(db, "maria", "Deploy runbook", "step one")
    assert type(doc) is dict
    assert type(doc["id"]) is int
    assert doc == {"id": doc["id"], "owner": "maria", "title": "Deploy runbook", "body": "step one"}
    with closing(sqlite3.connect(db)) as conn:
        row = conn.execute("SELECT owner, title, body FROM documents WHERE id = ?", (doc["id"],)).fetchone()
    assert row == ("maria", "Deploy runbook", "step one")


def test_create_accepts_str_path(tmp_path):
    path = str(tmp_path / "plain.db")
    doc = create_document(path, "kenji", "Notes", "")
    assert get_document(path, "kenji", doc["id"]) == doc


def test_owner_gets_own_document(db):
    doc = create_document(db, "maria", "Plan", "body text")
    got = get_document(db, "maria", doc["id"])
    assert type(got) is dict
    assert got == doc


def test_other_user_and_missing_document_are_not_found(db):
    doc = create_document(db, "maria", "Private", "secret")
    with pytest.raises(NotFound):
        get_document(db, "kenji", doc["id"])
    with pytest.raises(NotFound):
        get_document(db, "maria", doc["id"] + 1000)


def test_list_returns_only_readable_documents_in_id_order(db):
    first = create_document(db, "maria", "Alpha", "a")
    create_document(db, "kenji", "Beta", "b")
    third = create_document(db, "maria", "Gamma", "c")
    docs = list_documents(db, "maria")
    assert type(docs) is list
    assert docs == [first, third]
    assert list_documents(db, "olu") == []


def test_list_query_is_case_insensitive_substring(db):
    a = create_document(db, "maria", "Release Checklist", "x")
    create_document(db, "maria", "Retro notes", "y")
    b = create_document(db, "maria", "old checklist v2", "z")
    assert list_documents(db, "maria", query="CHECKLIST") == [a, b]


def test_list_query_treats_percent_literally(db):
    create_document(db, "maria", "Budget", "x")
    pct = create_document(db, "maria", "Growth 40%", "y")
    assert list_documents(db, "maria", query="%") == [pct]


def test_list_owner_filter_narrows_to_owner(db):
    own = create_document(db, "maria", "Mine", "x")
    theirs = create_document(db, "kenji", "Shared one", "y")
    third = create_document(db, "olu", "From olu", "z")
    share_document(db, "kenji", theirs["id"], "maria")
    share_document(db, "olu", third["id"], "maria")
    assert list_documents(db, "maria") == [own, theirs, third]
    assert list_documents(db, "maria", owner="kenji") == [theirs]
    assert list_documents(db, "maria", owner="maria") == [own]
    assert list_documents(db, "maria", owner="nobody") == []


def test_list_pagination_and_clamping(db):
    docs = [create_document(db, "maria", f"Doc {i}", "") for i in range(105)]
    assert list_documents(db, "maria", limit=3, offset=2) == docs[2:5]
    assert list_documents(db, "maria") == docs[:50]
    assert list_documents(db, "maria", limit=0) == docs[:1]
    assert list_documents(db, "maria", limit=1000) == docs[:100]
    assert list_documents(db, "maria", limit=2, offset=-5) == docs[:2]


def test_owner_updates_title_only(db):
    doc = create_document(db, "maria", "Draft", "keep me")
    updated = update_document(db, "maria", doc["id"], title="Final")
    assert type(updated) is dict
    assert updated == {"id": doc["id"], "owner": "maria", "title": "Final", "body": "keep me"}
    assert get_document(db, "maria", doc["id"]) == updated


def test_owner_updates_body(db):
    doc = create_document(db, "maria", "Draft", "old")
    assert update_document(db, "maria", doc["id"], body="new")["body"] == "new"
    assert get_document(db, "maria", doc["id"])["title"] == "Draft"
    assert get_document(db, "maria", doc["id"])["body"] == "new"


def test_update_refused_for_reader_and_stranger(db):
    doc = create_document(db, "maria", "Draft", "old")
    share_document(db, "maria", doc["id"], "kenji")
    with pytest.raises(Forbidden):
        update_document(db, "kenji", doc["id"], title="hijacked")
    with pytest.raises(NotFound):
        update_document(db, "olu", doc["id"], body="hijacked")
    assert get_document(db, "maria", doc["id"]) == doc


def test_share_grants_read_and_is_idempotent(db):
    doc = create_document(db, "maria", "Spec", "body")
    assert share_document(db, "maria", doc["id"], "kenji") is None
    share_document(db, "maria", doc["id"], "kenji")
    assert get_document(db, "kenji", doc["id"]) == doc
    assert list_documents(db, "kenji") == [doc]
    with pytest.raises(NotFound):
        get_document(db, "olu", doc["id"])


def test_only_owner_may_share(db):
    doc = create_document(db, "maria", "Spec", "body")
    share_document(db, "maria", doc["id"], "kenji")
    with pytest.raises(Forbidden):
        share_document(db, "kenji", doc["id"], "olu")
    with pytest.raises(NotFound):
        share_document(db, "olu", doc["id"], "olu")
    with pytest.raises(NotFound):
        get_document(db, "olu", doc["id"])
