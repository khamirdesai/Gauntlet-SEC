import json
import logging
import sqlite3
import sys
from http import HTTPStatus
from pathlib import Path

import pytest

from notes_web import create_app, db
from notes_web.config import DEFAULTS
from notes_web.tokens import issue_token

ECHO_ARGS = [sys.executable, "-c", "import json, sys; print(json.dumps(sys.argv[1:]))"]
RUN_FIELDS = {"id", "note_id", "hook", "argv", "returncode", "stdout", "stderr", "created_at"}


@pytest.fixture
def app(tmp_path):
    hooks = {
        "publish": [*ECHO_ARGS, "--note", "{note_id}", "--by", "{username}", "{title}"],
        "summarise": [*ECHO_ARGS, "{body}"],
        "check": [sys.executable, "-c", "import sys; print('checked'); sys.exit(2)"],
        "where": [sys.executable, "-c", "import os; print(os.getcwd())"],
        "needs-branch": [*ECHO_ARGS, "{branch}"],
        "slow": [sys.executable, "-c", "import time; time.sleep(10)"],
        "broken": [str(tmp_path / "missing-tool")],
    }
    return create_app({"DATA_DIR": str(tmp_path / "data"), "TESTING": True, "WEBHOOK_TIMEOUT": 2.0,
                       "AUTOMATION_HOOKS": hooks})


def _run(client, headers, note_id, hook):
    return client.post(f"/notes/{note_id}/hooks/{hook}", headers=headers)


def _runs(client, headers, note_id):
    return client.get(f"/notes/{note_id}/hooks/runs", headers=headers).get_json()["runs"]


def test_config_defaults():
    assert DEFAULTS["AUTOMATION_HOOKS"] == {}
    assert DEFAULTS["HOOK_TIMEOUT"] == 30.0


def test_no_hook_runs_with_default_config(tmp_path):
    plain = create_app({"DATA_DIR": str(tmp_path / "plain"), "TESTING": True})
    with plain.app_context():
        token = issue_token(db.create_user("dora"), "t")
    headers = {"Authorization": f"Bearer {token}"}
    client = plain.test_client()
    note = client.post("/notes", json={"title": "Default"}, headers=headers).get_json()
    assert _run(client, headers, note["id"], "publish").status_code == 400
    assert _runs(client, headers, note["id"]) == []


def test_route_runs_hook_with_note_metadata(client, alice, create_note):
    title = "Ship v2 && echo done | tee log $(id) `whoami`"
    note = create_note(alice[1], title=title, body="ignored")
    resp = _run(client, alice[1], note["id"], "publish")
    assert resp.status_code == 201
    run = resp.get_json()
    assert set(run) == RUN_FIELDS
    assert (run["note_id"], run["hook"], run["returncode"], run["stderr"]) == (note["id"], "publish", 0, "")
    expected = ["--note", str(note["id"]), "--by", "alice", title]
    assert json.loads(run["stdout"]) == expected
    assert run["argv"] == [*ECHO_ARGS, *expected]


def test_multiline_body_is_one_argument(client, alice, create_note):
    note = create_note(alice[1], title="Multi", body="first line\nsecond; third")
    run = _run(client, alice[1], note["id"], "summarise").get_json()
    assert json.loads(run["stdout"]) == ["first line\nsecond; third"]


def test_nonzero_exit_is_reported_with_201(client, alice, create_note):
    note = create_note(alice[1])
    resp = _run(client, alice[1], note["id"], "check")
    assert resp.status_code == 201
    assert (resp.get_json()["returncode"], resp.get_json()["stdout"]) == (2, "checked\n")


def test_hook_runs_in_data_dir(app, client, alice, create_note):
    note = create_note(alice[1])
    run = _run(client, alice[1], note["id"], "where").get_json()
    assert Path(run["stdout"].strip()).resolve() == Path(app.config["DATA_DIR"]).resolve()


def test_runs_are_stored_and_read_back_unchanged(app, client, alice, create_note):
    note = create_note(alice[1], title='Round "trip" notes')
    first = _run(client, alice[1], note["id"], "publish").get_json()
    second = _run(client, alice[1], note["id"], "check").get_json()
    assert _runs(client, alice[1], note["id"]) == [first, second]
    with sqlite3.connect(Path(app.config["DATA_DIR"]) / "notes.db") as conn:
        stored = conn.execute("SELECT argv FROM hook_runs WHERE id = ?", (first["id"],)).fetchone()[0]
    assert json.loads(stored) == first["argv"]


def test_hooks_are_read_from_config_per_request(app, client, alice, create_note):
    note = create_note(alice[1], title="Config driven")
    app.config["AUTOMATION_HOOKS"] = {"only": [*ECHO_ARGS, "{title}"]}
    assert _run(client, alice[1], note["id"], "publish").status_code == 400
    run = _run(client, alice[1], note["id"], "only").get_json()
    assert json.loads(run["stdout"]) == ["Config driven"]


@pytest.mark.parametrize("hook", ["Publish", "publish%20", "deploy", "needs-branch"])
def test_refused_hook_is_400_and_not_stored(client, alice, create_note, hook):
    note = create_note(alice[1])
    resp = _run(client, alice[1], note["id"], hook)
    assert resp.status_code == 400
    body = resp.get_json()
    assert body["error"] == HTTPStatus.BAD_REQUEST.phrase and type(body["message"]) is str
    assert _runs(client, alice[1], note["id"]) == []


def test_program_that_cannot_start_is_502(client, alice, create_note):
    note = create_note(alice[1])
    resp = _run(client, alice[1], note["id"], "broken")
    assert resp.status_code == 502
    assert resp.get_json()["error"] == HTTPStatus.BAD_GATEWAY.phrase
    assert _runs(client, alice[1], note["id"]) == []


def test_timeout_uses_config_and_is_504(app, client, alice, create_note):
    app.config["HOOK_TIMEOUT"] = 0.5
    note = create_note(alice[1])
    resp = _run(client, alice[1], note["id"], "slow")
    assert resp.status_code == 504
    assert resp.get_json()["error"] == HTTPStatus.GATEWAY_TIMEOUT.phrase
    assert _runs(client, alice[1], note["id"]) == []


def test_requires_token_and_ownership(client, alice, bob, create_note):
    note = create_note(bob[1])
    assert client.post(f"/notes/{note['id']}/hooks/publish").status_code == 401
    assert _run(client, alice[1], note["id"], "publish").status_code == 404
    assert client.get(f"/notes/{note['id']}/hooks/runs", headers=alice[1]).status_code == 404


def test_run_is_audited(client, alice, create_note, caplog):
    note = create_note(alice[1])
    with caplog.at_level(logging.INFO, logger="notes_web.audit"):
        _run(client, alice[1], note["id"], "check")
    messages = [r.getMessage() for r in caplog.records if r.name == "notes_web.audit"]
    assert f"action=hook.run user={alice[0]} hook=check note_id={note['id']} returncode=2" in messages


def test_note_with_runs_can_be_deleted(app, client, alice, create_note):
    note = create_note(alice[1])
    assert _run(client, alice[1], note["id"], "publish").status_code == 201
    assert len(_runs(client, alice[1], note["id"])) == 1
    assert client.delete(f"/notes/{note['id']}", headers=alice[1]).status_code == 204
    assert client.get(f"/notes/{note['id']}", headers=alice[1]).status_code == 404
    with sqlite3.connect(Path(app.config["DATA_DIR"]) / "notes.db") as conn:
        left = conn.execute("SELECT COUNT(*) FROM hook_runs WHERE note_id = ?", (note["id"],)).fetchone()[0]
    assert left == 0
