import logging

import pytest

from notes_web.redacted_audit import SINK_FIELDS, audit

LOGGER_NAME = "notes_web.tests.redacted_audit"
HF = "hf_TESTONLYq8w7e6r5t4y3"
SK = "sk-proj-TESTONLY_z9x8-c7v6"
GHP = "ghp_TESTONLYm1n2b3v4c5"


@pytest.fixture
def audit_logger(caplog):
    caplog.set_level(logging.DEBUG, logger=LOGGER_NAME)
    return logging.getLogger(LOGGER_NAME)


def _records(caplog):
    return [r for r in caplog.records if r.name == LOGGER_NAME]


def test_sink_fields_constant():
    assert type(SINK_FIELDS) is frozenset
    assert SINK_FIELDS == frozenset({"action", "user", "status", "resource"})


def test_info_record_is_one_line_with_all_fields(audit_logger, caplog):
    result = audit(audit_logger, "folder.rename", user=41, resource="folder/9", status="renamed")
    records = _records(caplog)
    assert len(records) == 1
    assert records[0].levelno == logging.INFO
    message = records[0].getMessage()
    assert "\n" not in message and "\r" not in message
    for text in ("folder.rename", "folder/9", "renamed", "41"):
        assert text in message
    assert type(result) is dict
    assert result == {"action": "folder.rename", "user": 41, "status": "renamed", "resource": "folder/9"}


def test_sink_receives_only_allowlisted_fields(audit_logger, caplog):
    received = []
    result = audit(audit_logger, "share.create", sink=received.append, user="u-3", status="granted",
                   resource="note/77", client_ip="203.0.113.5", note_title="Budget")
    assert received == [{"action": "share.create", "user": "u-3", "status": "granted", "resource": "note/77"}]
    assert type(result) is dict and result == received[0]
    message = _records(caplog)[0].getMessage()
    assert "203.0.113.5" in message and "Budget" in message


def test_sink_payload_omits_fields_not_given(audit_logger):
    received = []
    result = audit(audit_logger, "session.start", sink=received.append, user=5, device="tablet")
    assert received == [{"action": "session.start", "user": 5}]
    assert result == {"action": "session.start", "user": 5}


def test_without_sink_returns_payload(audit_logger, caplog):
    result = audit(audit_logger, "export.run", resource="archive", rows=12)
    assert result == {"action": "export.run", "resource": "archive"}
    records = _records(caplog)
    assert len(records) == 1
    message = records[0].getMessage()
    for text in ("export.run", "archive", "rows", "12"):
        assert text in message


def test_error_is_logged_at_error_level_and_not_sent_to_sink(audit_logger, caplog):
    received = []
    exc = PermissionError("quota exceeded for workspace 8")
    result = audit(audit_logger, "upload.store", sink=received.append, error=exc, user=8, status="failed")
    records = _records(caplog)
    assert len(records) == 1 and records[0].levelno == logging.ERROR
    message = records[0].getMessage()
    assert "upload.store" in message
    assert "PermissionError" in message and "quota exceeded for workspace 8" in message
    assert received == [{"action": "upload.store", "user": 8, "status": "failed"}]
    assert result == received[0]


def test_token_like_secrets_are_replaced(audit_logger, caplog):
    received = []
    result = audit(audit_logger, "model.pull", sink=received.append, user=3,
                   resource=f"weights via {HF}", status=f"retry {SK} then {GHP}", origin=f"mirror {HF}")
    message = _records(caplog)[0].getMessage()
    for secret in (HF, SK, GHP, "TESTONLY"):
        assert secret not in message
        assert secret not in repr(received) and secret not in repr(result)
    assert result["resource"] == "weights via ***"
    assert result["status"] == "retry *** then ***"
    assert "mirror ***" in message
    assert "model.pull" in message


def test_bearer_and_sensitive_field_values_are_hidden(audit_logger, caplog):
    jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiI0MiJ9.c2lnbmF0dXJl"
    result = audit(audit_logger, "api.call", user=4, resource=f"bearer {jwt}",
                   access_token="opaque-7781", DB_PASSWORD=99887766, apiKey="k-55aa")
    message = _records(caplog)[0].getMessage()
    for secret in (jwt, "opaque-7781", "99887766", "k-55aa"):
        assert secret not in message and secret not in repr(result)
    assert message.count("***") >= 4
    assert "api.call" in message


def test_nested_values_are_redacted_and_input_untouched(audit_logger, caplog):
    received = []
    resource = {"headers": {"AUTHORIZATION": "Basic dXNlcjpodW50ZXIy"}, "refs": ["ok", GHP], "name": "sync"}
    result = audit(audit_logger, "sync.push", sink=received.append, resource=resource)
    message = _records(caplog)[0].getMessage()
    for secret in ("dXNlcjpodW50ZXIy", GHP):
        assert secret not in message and secret not in repr(received) and secret not in repr(result)
    assert result["resource"]["name"] == "sync"
    assert result["resource"]["refs"][0] == "ok"
    assert resource["refs"][1] == GHP
    assert resource["headers"]["AUTHORIZATION"] == "Basic dXNlcjpodW50ZXIy"


def test_line_breaks_are_neutralised(audit_logger, caplog):
    received = []
    result = audit(audit_logger, "note.update\r\naction=admin.grant", sink=received.append,
                   user=6, status="ok\nERROR forged entry", comment="a\rb")
    records = _records(caplog)
    assert len(records) == 1
    message = records[0].getMessage()
    assert "\n" not in message and "\r" not in message
    assert len(message.splitlines()) == 1
    assert "forged entry" in message
    assert all("\n" not in str(v) and "\r" not in str(v) for v in result.values())
    assert received == [result]


def test_error_message_line_breaks_are_neutralised(audit_logger, caplog):
    audit(audit_logger, "job.run", error=RuntimeError("step 2 failed\nretrying later"), status="failed")
    records = _records(caplog)
    assert len(records) == 1 and records[0].levelno == logging.ERROR
    message = records[0].getMessage()
    assert "\n" not in message
    assert "RuntimeError" in message and "step 2 failed" in message
