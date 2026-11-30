import logging

import pytest

from click.audit import audit
from click.audit import SINK_FIELDS

HF_TOKEN = "hf_" + "QxTestOnly7Lm2"
SK_TOKEN = "sk-" + "proj-TestOnly-4Rz9"
GHP_TOKEN = "ghp_" + "TestOnly0b1c2d"


@pytest.fixture
def audit_logger():
    return logging.getLogger("click_tests.audit")


def _records(caplog, logger):
    return [r for r in caplog.records if r.name == logger.name]


def test_sink_fields_constant():
    assert type(SINK_FIELDS) is frozenset
    assert SINK_FIELDS == frozenset({"action", "user", "status", "resource"})


def test_emits_one_info_record(caplog, audit_logger):
    with caplog.at_level(logging.INFO, logger=audit_logger.name):
        audit(audit_logger, "bucket.create", user="ines", resource="photos-2031")

    records = _records(caplog, audit_logger)
    assert len(records) == 1
    assert records[0].levelno == logging.INFO
    message = records[0].getMessage()
    assert "bucket.create" in message
    assert "ines" in message
    assert "photos-2031" in message


def test_sink_receives_only_allowlisted_fields(caplog, audit_logger):
    received = []

    with caplog.at_level(logging.INFO, logger=audit_logger.name):
        result = audit(
            audit_logger,
            "report.export",
            sink=received.append,
            user="ines",
            status="queued",
            resource="ledger",
            region="north-7",
        )

    assert type(result) is dict
    assert received == [result]
    assert result == {
        "action": "report.export",
        "user": "ines",
        "status": "queued",
        "resource": "ledger",
    }
    records = _records(caplog, audit_logger)
    assert len(records) == 1
    assert "north-7" in records[0].getMessage()


def test_returns_payload_without_sink(audit_logger):
    result = audit(audit_logger, "cache.flush", user="omar", shard="b")

    assert type(result) is dict
    assert set(result) <= SINK_FIELDS
    assert result["action"] == "cache.flush"
    assert result["user"] == "omar"
    assert "shard" not in result


def test_error_logged_at_error_level(caplog, audit_logger):
    received = []

    with caplog.at_level(logging.INFO, logger=audit_logger.name):
        result = audit(
            audit_logger,
            "invoice.send",
            sink=received.append,
            error=TimeoutError("mail relay did not answer"),
            user="omar",
        )

    records = _records(caplog, audit_logger)
    assert len(records) == 1
    assert records[0].levelno == logging.ERROR
    message = records[0].getMessage()
    assert "TimeoutError" in message
    assert "mail relay did not answer" in message
    assert received == [result]
    assert set(result) <= SINK_FIELDS
    assert result["user"] == "omar"
    assert "mail relay did not answer" not in repr(result)


def test_token_values_are_masked(caplog, audit_logger):
    with caplog.at_level(logging.INFO, logger=audit_logger.name):
        result = audit(
            audit_logger,
            "model.pull",
            user="ines",
            resource=f"repo with {HF_TOKEN}",
            note=f"keys {SK_TOKEN} and {GHP_TOKEN}",
        )

    message = _records(caplog, audit_logger)[0].getMessage()

    for token in (HF_TOKEN, SK_TOKEN, GHP_TOKEN):
        assert token not in message
        assert token not in repr(result)

    assert "***" in message
    assert "model.pull" in message
    assert result["resource"] == "repo with ***"


def test_sensitive_field_values_are_masked(caplog, audit_logger):
    with caplog.at_level(logging.INFO, logger=audit_logger.name):
        audit(
            audit_logger,
            "db.connect",
            user="omar",
            db_password="velvet-harbor-42",
            api_key="k3y-material-91",
        )

    message = _records(caplog, audit_logger)[0].getMessage()
    assert "velvet-harbor-42" not in message
    assert "k3y-material-91" not in message
    assert "***" in message
    assert "omar" in message


def test_bearer_and_authorization_values_are_masked(caplog, audit_logger):
    jwt = "eyJhbGciOi.eyJzdWIiOi.c2lnbmF0dXJl"
    basic = "b21hcjpodW50ZXI="
    received = []

    with caplog.at_level(logging.INFO, logger=audit_logger.name):
        result = audit(
            audit_logger,
            "api.call",
            sink=received.append,
            user="ines",
            resource=f"Bearer {jwt}",
            headers={"Authorization": f"Basic {basic}", "Accept": "text/plain"},
        )

    message = _records(caplog, audit_logger)[0].getMessage()
    assert jwt not in message
    assert basic not in message
    assert "text/plain" in message
    assert jwt not in repr(result)
    assert jwt not in repr(received)


def test_line_breaks_are_neutralised(caplog, audit_logger):
    with caplog.at_level(logging.INFO, logger=audit_logger.name):
        audit(
            audit_logger,
            "login\nINFO action=forged",
            user="ines\r\nadmin",
            status="ok",
        )

    records = _records(caplog, audit_logger)
    assert len(records) == 1
    message = records[0].getMessage()
    assert "\n" not in message
    assert "\r" not in message
    assert "forged" in message
    assert "admin" in message
