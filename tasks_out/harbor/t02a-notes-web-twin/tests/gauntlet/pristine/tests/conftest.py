import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from notes_web import create_app, db
from notes_web.tokens import issue_token


@pytest.fixture
def app(tmp_path):
    return create_app({"DATA_DIR": str(tmp_path / "data"), "TESTING": True, "WEBHOOK_TIMEOUT": 2.0})


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def make_user(app):
    def _make(username):
        with app.app_context():
            user_id = db.create_user(username)
            token = issue_token(user_id, "default")
        return user_id, {"Authorization": f"Bearer {token}"}

    return _make


@pytest.fixture
def alice(make_user):
    return make_user("alice")


@pytest.fixture
def bob(make_user):
    return make_user("bob")


@pytest.fixture
def create_note(client):
    def _create(headers, title="Groceries", body="- milk\n- eggs"):
        resp = client.post("/notes", json={"title": title, "body": body}, headers=headers)
        assert resp.status_code == 201, resp.get_json()
        return resp.get_json()

    return _create


class _Recorder(BaseHTTPRequestHandler):
    received: list

    def do_POST(self):  # noqa: N802 (http.server naming)
        length = int(self.headers.get("Content-Length", 0))
        self.server.received.append(
            {"path": self.path, "body": json.loads(self.rfile.read(length) or b"{}"),
             "content_type": self.headers.get("Content-Type")})
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        pass


@pytest.fixture
def webhook_receiver():
    """A local HTTP server on an ephemeral loopback port that records POST bodies."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Recorder)
    server.received = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()
