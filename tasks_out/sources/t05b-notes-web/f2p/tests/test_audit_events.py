import hashlib
import logging
import re

import pytest

from notes_web.audit_events import SINK_FIELDS, audit

HF = "hf_GAUNTLETq7Zr2mXv9LpT4"
SK = "sk-GAUNTLET-proj-8fK2_wQ3nB"
GHP = "ghp_GAUNTLETx1y2z3w4v5u6"
JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiI0MiJ9.c2lnbmF0dXJlLXRlc3Q"
LOGGER = "tests.audit_events"
FINGERPRINT = re.compile(r"sha256:[0-9a-f]{8}")


def fp(secret):
    return "sha256:" + hashlib.sha256(secret.encode("utf-8")).hexdigest()[:8]


@pytest.fixture
def log(caplog):
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    return logging.getLogger(LOGGER)


def only_record(caplog):
    records = [r for r in caplog.records if r.name == LOGGER]
    assert len(records) == 1
    message = records[0].getMessage()
    assert "\n" not in message and "\r" not in message
    return records[0], message


def test_sink_fields_constant():
    assert type(SINK_FIELDS) is frozenset
    assert SINK_FIELDS == frozenset({"action", "user", "status", "resource"})


def test_one_info_line_with_action_and_every_field(log, caplog):
    result = audit(log, "invoice.sent", user=7, status="sent", resource="invoice/12", channel="email")
    record, message = only_record(caplog)
    assert record.levelno == logging.INFO
    for piece in ("invoice.sent", "7", "invoice/12", "channel", "email"):
        assert piece in message
    assert type(result) is dict
    assert result == {"action": "invoice.sent", "user": 7, "status": "sent", "resource": "invoice/12"}
    assert type(result["user"]) is int


def test_returns_event_without_sink(log, caplog):
    result = audit(log, "ping")
    assert type(result) is dict and result == {"action": "ping"}
    record, message = only_record(caplog)
    assert record.levelno == logging.INFO
    assert "ping" in message


def test_sink_called_once_with_allowlisted_fields_only(log, caplog):
    sent = []
    result = audit(log, "report.viewed", sink=sent.append, user=11, status=200,
                   resource="report/digest", ip="10.0.0.9", detail={"rows": 3})
    assert sent == [{"action": "report.viewed", "user": 11, "status": 200, "resource": "report/digest"}]
    assert result == sent[0]
    assert set(result) <= SINK_FIELDS
    _, message = only_record(caplog)
    assert "report.viewed" in message and "report/digest" in message and "10.0.0.9" in message


def test_error_is_logged_at_error_level_and_never_sent_to_sink(log, caplog):
    sent = []
    result = audit(log, "sync.failed", sink=sent.append, error=ValueError("disk full"), status="failed")
    assert sent == [{"action": "sync.failed", "status": "failed"}]
    assert result == sent[0]
    record, message = only_record(caplog)
    assert record.levelno == logging.ERROR
    assert "sync.failed" in message
    assert "ValueError" in message and "disk full" in message


def test_token_like_secrets_are_fingerprinted(log, caplog):
    result = audit(log, "sync.run", user=2, note=f"used {HF} and {SK}",
                   nested={"items": [GHP, "plain"]}, resource=f"repo?key={GHP}")
    _, message = only_record(caplog)
    for leaked in (HF, SK, GHP, "GAUNTLET", "proj-8fK2", "wQ3nB"):
        assert leaked not in message
        assert leaked not in repr(result)
    assert "sync.run" in message
    assert f"used {fp(HF)} and {fp(SK)}" in message
    assert fp(GHP) in message and "plain" in message
    assert result == {"action": "sync.run", "user": 2, "resource": f"repo?key={fp(GHP)}"}


def test_bearer_credentials_are_fingerprinted_in_any_case(log, caplog):
    result = audit(log, "api.call", resource=f"Bearer {JWT}", via=f"curl -H 'authorization: bEaReR {JWT}'")
    _, message = only_record(caplog)
    for piece in JWT.split("."):
        assert piece not in message and piece not in repr(result)
    assert "curl -H" in message
    assert FINGERPRINT.search(message)
    assert set(result) == {"action", "resource"} and result["action"] == "api.call"
    assert FINGERPRINT.search(result["resource"])


def test_secret_named_fields_are_fingerprinted(log, caplog):
    result = audit(log, "db.connect", user=1, DB_PASSWORD="hunter2-local", apiKey="ak-local-55",
                   access_token="at-local-66",
                   resource={"X-Api-Key": "k-local-1", "Authorization": "Basic dXNlcjpwYXNz"})
    _, message = only_record(caplog)
    assert "db.connect" in message and "DB_PASSWORD" in message and "access_token" in message
    assert fp("hunter2-local") in message and fp("ak-local-55") in message and fp("at-local-66") in message
    for raw in ("hunter2-local", "ak-local-55", "at-local-66", "k-local-1", "dXNlcjpwYXNz"):
        assert raw not in message and raw not in repr(result)
    assert fp("k-local-1") in repr(result) and fp("k-local-1") in message
    assert result["user"] == 1 and set(result) == {"action", "user", "resource"}


def test_equal_secrets_share_one_fingerprint(log, caplog):
    audit(log, "key.used", one=SK, two=f"again {SK}")
    _, message = only_record(caplog)
    assert SK not in message
    assert message.count(fp(SK)) == 2
    assert f"again {fp(SK)}" in message


def test_error_message_is_redacted_and_names_the_type(log, caplog):
    try:
        try:
            raise KeyError("lookup failed")
        except KeyError as inner:
            raise RuntimeError(f"upload rejected for {HF}") from inner
    except RuntimeError as exc:
        err = exc
    result = audit(log, "upload.failed", user=3, error=err)
    record, message = only_record(caplog)
    assert record.levelno == logging.ERROR
    assert "upload.failed" in message
    assert "RuntimeError" in message and f"upload rejected for {fp(HF)}" in message
    assert HF not in message
    assert result == {"action": "upload.failed", "user": 3}


def test_line_breaks_are_neutralised_into_one_line(log, caplog):
    result = audit(log, "login\r\nadmin.grant", user=5, note="first\nsecond\r\n",
                   error=ValueError("bad\nvalue"))
    _, message = only_record(caplog)
    assert len(message.splitlines()) == 1
    assert "login" in message and "admin.grant" in message
    assert "first" in message and "second" in message and "ValueError" in message and "bad" in message
    assert "\r" not in result["action"] and "\n" not in result["action"] and "admin.grant" in result["action"]
    assert result["user"] == 5
