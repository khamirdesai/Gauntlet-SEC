import json
from pathlib import Path

from notes_web import create_app, db
from notes_web.config import DEFAULTS
from notes_web.tokens import issue_token
from notes_web.tool_registry import entry_hash

TOOLS = {"tools": {
    "word-count": {"command": ["wc", "-w", "notes.md"], "description": "Count words"},
    "backup": {"command": ["tar", "czf", "backup.tgz", "notes"], "description": "Archive the notes"},
}}


def _install_tools(app, data=TOOLS):
    path = Path(app.config["DATA_DIR"]) / "tools.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _approve(app, name, approver="sam"):
    return app.test_cli_runner().invoke(args=["approve-tool", name, "--approver", approver])


def _statuses(client, headers):
    resp = client.get("/tools", headers=headers)
    assert resp.status_code == 200
    return sorted((t["name"], t["status"]) for t in resp.get_json()["tools"])


def test_config_defaults():
    assert DEFAULTS["TOOLS_FILE"] is None
    assert DEFAULTS["TOOL_APPROVALS_FILE"] is None


def test_tools_routes_require_login(client):
    assert client.get("/tools").status_code == 401
    assert client.get("/tools/backup").status_code == 401


def test_listing_without_tools_file_is_empty(client, alice):
    resp = client.get("/tools", headers=alice[1])
    assert resp.status_code == 200
    assert resp.get_json() == {"tools": []}


def test_listing_shows_pending_tools(app, client, alice):
    _install_tools(app)
    assert _statuses(client, alice[1]) == [("backup", "pending"), ("word-count", "pending")]


def test_cli_approval_round_trips_to_routes(app, client, alice):
    _install_tools(app)
    result = _approve(app, "word-count")
    assert result.exit_code == 0, result.output
    assert result.output.strip() == entry_hash("word-count", TOOLS["tools"]["word-count"])
    assert (Path(app.config["DATA_DIR"]) / "tool-approvals.json").is_file()
    resp = client.get("/tools/word-count", headers=alice[1])
    assert resp.status_code == 200
    assert resp.get_json() == {"name": "word-count", "status": "approved", "command": ["wc", "-w", "notes.md"]}
    assert _statuses(client, alice[1]) == [("backup", "pending"), ("word-count", "approved")]


def test_unapproved_tool_is_403_with_json_error(app, client, alice):
    _install_tools(app)
    resp = client.get("/tools/backup", headers=alice[1])
    assert resp.status_code == 403
    body = resp.get_json()
    assert body["error"] == "Forbidden"
    assert type(body["message"]) is str


def test_changed_tool_is_listed_and_refused(app, client, alice):
    _install_tools(app)
    assert _approve(app, "backup").exit_code == 0
    assert client.get("/tools/backup", headers=alice[1]).status_code == 200
    edited = {**TOOLS["tools"]["backup"], "command": ["tar", "czf", "other.tgz", "notes"]}
    _install_tools(app, {"tools": {**TOOLS["tools"], "backup": edited}})
    assert _statuses(client, alice[1]) == [("backup", "changed"), ("word-count", "pending")]
    resp = client.get("/tools/backup", headers=alice[1])
    assert resp.status_code == 403
    assert resp.get_json()["error"] == "Forbidden"


def test_unknown_tool_is_404_and_cli_fails(app, client, alice):
    _install_tools(app)
    resp = client.get("/tools/deploy", headers=alice[1])
    assert resp.status_code == 404
    assert resp.get_json()["error"] == "Not Found"
    assert _approve(app, "deploy").exit_code == 1
    assert not (Path(app.config["DATA_DIR"]) / "tool-approvals.json").exists()


def test_missing_tools_file_is_404_and_cli_fails(app, client, alice):
    assert client.get("/tools/backup", headers=alice[1]).status_code == 404
    assert _approve(app, "backup").exit_code == 1


def test_config_keys_choose_the_files(tmp_path):
    custom = tmp_path / "custom"
    custom.mkdir()
    tools_file = custom / "registry.json"
    approvals_file = custom / "approved.json"
    tools_file.write_text(json.dumps(TOOLS), encoding="utf-8")
    app = create_app({"DATA_DIR": str(tmp_path / "data"), "TESTING": True,
                      "TOOLS_FILE": str(tools_file), "TOOL_APPROVALS_FILE": str(approvals_file)})
    with app.app_context():
        token = issue_token(db.create_user("pat"), "default")
    headers = {"Authorization": f"Bearer {token}"}
    assert _approve(app, "backup").exit_code == 0
    assert approvals_file.is_file()
    assert not (tmp_path / "data" / "tool-approvals.json").exists()
    resp = app.test_client().get("/tools/backup", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["command"] == ["tar", "czf", "backup.tgz", "notes"]
