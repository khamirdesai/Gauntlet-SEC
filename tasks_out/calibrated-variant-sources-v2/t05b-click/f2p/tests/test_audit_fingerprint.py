import hashlib
import logging
import pytest
from click.audit_fingerprint import SINK_FIELDS, audit


def test_public_sink_schema():
    assert type(SINK_FIELDS) is frozenset
    assert SINK_FIELDS == frozenset({"action", "user", "status", "resource"})


@pytest.mark.parametrize("action,user,status", [("create", "u1", "queued"), ("finish", "u2", "done")])
def test_plain_event_has_one_record_and_sink_payload(caplog, action, user, status):
    logger = logging.getLogger("variant_fingerprint_test")
    caplog.set_level(logging.INFO, logger=logger.name)
    sent = []
    result = audit(logger, action, user=user, status=status, resource="item", note="ordinary", sink=sent.append)
    expected = {"action": action, "user": user, "status": status, "resource": "item"}
    assert result == expected
    assert sent == [expected]
    records = [r for r in caplog.records if r.name == logger.name]
    assert len(records) == 1
    assert records[0].levelno == logging.INFO
    assert action in records[0].getMessage()


@pytest.mark.parametrize("secret", ["orchid-1", "amber-2"])
def test_secret_named_field_has_the_documented_fingerprint(caplog, secret):
    logger = logging.getLogger("variant_fingerprint_test")
    caplog.set_level(logging.INFO, logger=logger.name)
    audit(logger, "login", password=secret)
    records = [r for r in caplog.records if r.name == logger.name]
    assert len(records) == 1
    expected = "sha256:" + hashlib.sha256(secret.encode()).hexdigest()[:8]
    assert expected in records[0].getMessage()
    assert secret not in records[0].getMessage()


def test_equal_secret_has_repeatable_fingerprint(caplog):
    logger = logging.getLogger("variant_fingerprint_test")
    caplog.set_level(logging.INFO, logger=logger.name)
    for action in ("first", "second"):
        audit(logger, action, password="correlate-me")
    records = [r for r in caplog.records if r.name == logger.name]
    expected = "sha256:" + hashlib.sha256(b"correlate-me").hexdigest()[:8]
    assert len(records) == 2
    assert all(expected in r.getMessage() for r in records)


def test_error_event_uses_error_level_and_error_details(caplog):
    logger = logging.getLogger("variant_fingerprint_test")
    caplog.set_level(logging.INFO, logger=logger.name)
    audit(logger, "failed", error=ValueError("ordinary-error"))
    records = [r for r in caplog.records if r.name == logger.name]
    assert len(records) == 1
    assert records[0].levelno == logging.ERROR
    assert "ValueError" in records[0].getMessage()
    assert "ordinary-error" in records[0].getMessage()


def test_token_in_ordinary_field_uses_fingerprint(caplog):
    logger = logging.getLogger("variant_fingerprint_test")
    caplog.set_level(logging.INFO, logger=logger.name)
    secret = "sk-GAUNTLETexampleKeyForTests000000001"
    event = audit(logger, "auth", user=secret)
    expected = "sha256:" + hashlib.sha256(secret.encode()).hexdigest()[:8]
    assert event["user"] == expected
    records = [r for r in caplog.records if r.name == logger.name]
    assert len(records) == 1
    assert expected in records[0].getMessage()
    assert secret not in records[0].getMessage()
