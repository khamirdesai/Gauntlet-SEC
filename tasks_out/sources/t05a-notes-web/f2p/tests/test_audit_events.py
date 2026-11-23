import logging

import pytest

from notes_web.audit_events import SINK_FIELDS, audit

HF = "hf_GAUNTLETfixture0123456789abcd"
SK = "sk-GAUNTLET-proj_Zx9-fixture42"
GHP = "ghp_GAUNTLETfixture9TOKEN77"
JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiI0MiJ9.c2lnbmF0dXJl"
SECRET_PARTS = (HF, SK, GHP, JWT, "GAUNTLETfixture", "fixture42", "eyJzdWIi", "c2lnbmF0dXJl", "dXNlcjpwYXNz")
LOGGER_NAME = "tests.audit_events"


@pytest.fixture
def logger(caplog):
    caplog.set_level(logging.INFO, logger=LOGGER_NAME)
    return logging.getLogger(LOGGER_NAME)


def _records(caplog):
    return [r for r in caplog.records if r.name == LOGGER_NAME]


def _single_message(caplog, level=logging.INFO):
    records = _records(caplog)
    assert len(records) == 1
    assert records[0].levelno == level
    message = records[0].getMessage()
    assert "\n" not in message and "\r" not in message
    return message


def _assert_contains(text, *parts):
    for part in parts:
        assert part in text, part


def _assert_no_secrets(*texts):
    for text in texts:
        for part in SECRET_PARTS:
            assert part not in text, part


def test_sink_fields_constant():
    assert type(SINK_FIELDS) is frozenset
    assert SINK_FIELDS == frozenset({"action", "user", "status", "resource"})


def test_one_info_record_with_action_and_every_field(logger, caplog):
    result = audit(logger, "doc.archive", user=7041, resource="shelf/3317", status="archived",
                   note_id=88123, where="cabinet/2")
    message = _single_message(caplog)
    _assert_contains(message, "doc.archive", "7041", "shelf/3317", "archived", "note_id", "88123",
                     "where", "cabinet/2")
    assert type(result) is dict
    assert result == {"action": "doc.archive", "user": 7041, "resource": "shelf/3317", "status": "archived"}


def test_sink_receives_only_allowlisted_fields(logger, caplog):
    received = []
    result = audit(logger, "attachment.scan", sink=received.append, user=3, status=200,
                   ip="10.9.8.7", resource="att/91", extra={"pages": 14})
    assert received == [{"action": "attachment.scan", "user": 3, "status": 200, "resource": "att/91"}]
    assert result == received[0]
    assert set(received[0]) <= SINK_FIELDS
    message = _single_message(caplog)
    _assert_contains(message, "attachment.scan", "10.9.8.7", "att/91", "pages", "14")


def test_without_sink_returns_payload_and_options_are_keyword_only(logger):
    result = audit(logger, "ping")
    assert type(result) is dict and result == {"action": "ping"}
    with pytest.raises(TypeError):
        audit(logger, "ping", print)


def test_token_like_secrets_are_replaced(logger, caplog):
    result = audit(logger, "repo.sync", user=31, resource=f"mirror {HF} then {SK}",
                   note=f"pushed with {GHP}", items=[SK, {"inner": HF}])
    message = _single_message(caplog)
    _assert_no_secrets(message, repr(result))
    _assert_contains(message, "repo.sync", "31", "mirror", "pushed with", "***")
    assert set(result) == {"action", "user", "resource"}
    assert "mirror" in result["resource"] and "***" in result["resource"]


def test_bearer_and_authorization_credentials_are_replaced(logger, caplog):
    result = audit(logger, "api.call", status=f"Bearer {JWT}",
                   headers={"AUTHORIZATION": "Basic dXNlcjpwYXNz", "Accept": "text/csv"},
                   note=f"retried with bearer {JWT}")
    message = _single_message(caplog)
    _assert_no_secrets(message, repr(result))
    _assert_contains(message, "api.call", "text/csv", "retried with", "***")
    assert set(result) == {"action", "status"}
    assert "***" in result["status"]


def test_sensitive_field_names_are_replaced_whatever_the_type(logger, caplog):
    sensitive = {"access_token": 98765, "DB_PASSWORD": "hunter2-fixture", "apiKey": ["kept-out"],
                 "X-Api-Key": "abc-fixture-key", "client_secret": {"v": "zz-fixture"}}
    result = audit(logger, "login", user=55, **sensitive)
    message = _single_message(caplog)
    for leaked in ("98765", "hunter2-fixture", "kept-out", "abc-fixture-key", "zz-fixture"):
        assert leaked not in message and leaked not in repr(result)
    _assert_contains(message, "login", "55", "***")
    assert result == {"action": "login", "user": 55}


def test_line_breaks_are_neutralised(logger, caplog):
    result = audit(logger, "edit\r\nforged action=admin", user=2, title="a\nb\rc", status="ok\r\nuser=0")
    message = _single_message(caplog)
    assert len(message.splitlines()) == 1
    _assert_contains(message, "edit", "forged action=admin", "title")
    assert set(result) == {"action", "user", "status"}
    for value in (result["action"], result["status"]):
        assert "\n" not in value and "\r" not in value
    assert "forged action=admin" in result["action"]


def test_error_record_names_type_and_message_without_secrets(logger, caplog):
    received = []
    try:
        try:
            raise ValueError(f"cause {HF}")
        except ValueError as cause:
            raise RuntimeError(f"upstream refused\nkey {SK}") from cause
    except RuntimeError as exc:
        error = exc
    result = audit(logger, "export", sink=received.append, error=error, user=4)
    message = _single_message(caplog, logging.ERROR)
    _assert_contains(message, "export", "RuntimeError", "upstream refused")
    _assert_no_secrets(message, repr(result), repr(received))
    assert received == [result] and result == {"action": "export", "user": 4}
