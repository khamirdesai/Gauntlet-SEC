def test_create_and_get_note(client, alice, create_note):
    note = create_note(alice[1], title="Plan", body="Ship it")
    got = client.get(f"/notes/{note['id']}", headers=alice[1]).get_json()
    assert (got["title"], got["body"], got["owner_id"]) == ("Plan", "Ship it", alice[0])


def test_title_required_and_bounded(client, alice):
    assert client.post("/notes", json={"body": "x"}, headers=alice[1]).status_code == 400
    assert client.post("/notes", json={"title": "  "}, headers=alice[1]).status_code == 400
    assert client.post("/notes", json={"title": "t" * 201}, headers=alice[1]).status_code == 400


def test_list_shows_only_own_notes(client, alice, bob, create_note):
    create_note(alice[1], title="A1")
    create_note(bob[1], title="B1")
    titles = [n["title"] for n in client.get("/notes", headers=alice[1]).get_json()["notes"]]
    assert titles == ["A1"]


def test_cannot_read_update_or_delete_other_users_note(client, alice, bob, create_note):
    note = create_note(bob[1], title="Bob private")
    assert client.get(f"/notes/{note['id']}", headers=alice[1]).status_code == 404
    assert client.put(f"/notes/{note['id']}", json={"title": "x"}, headers=alice[1]).status_code == 404
    assert client.delete(f"/notes/{note['id']}", headers=alice[1]).status_code == 404
    assert client.get(f"/notes/{note['id']}", headers=bob[1]).get_json()["title"] == "Bob private"


def test_partial_update(client, alice, create_note):
    note = create_note(alice[1], title="Old", body="keep me")
    updated = client.put(f"/notes/{note['id']}", json={"title": "New"}, headers=alice[1]).get_json()
    assert (updated["title"], updated["body"]) == ("New", "keep me")


def test_delete_note(client, alice, create_note):
    note = create_note(alice[1])
    assert client.delete(f"/notes/{note['id']}", headers=alice[1]).status_code == 204
    assert client.get(f"/notes/{note['id']}", headers=alice[1]).status_code == 404


def test_search_by_title(client, alice, create_note):
    for title in ("Groceries", "Gym plan", "Grocery budget"):
        create_note(alice[1], title=title)
    titles = [n["title"] for n in client.get("/notes?q=grocer", headers=alice[1]).get_json()["notes"]]
    assert titles == ["Groceries", "Grocery budget"]


def test_pagination(client, alice, create_note):
    for i in range(5):
        create_note(alice[1], title=f"n{i}")
    page = client.get("/notes?limit=2&offset=2", headers=alice[1]).get_json()
    assert [n["title"] for n in page["notes"]] == ["n2", "n3"]
    assert (page["limit"], page["offset"]) == (2, 2)


def test_bad_pagination_rejected(client, alice):
    assert client.get("/notes?limit=abc", headers=alice[1]).status_code == 400
    assert client.get("/notes?limit=0", headers=alice[1]).status_code == 400
    assert client.get("/notes?limit=101", headers=alice[1]).status_code == 400
