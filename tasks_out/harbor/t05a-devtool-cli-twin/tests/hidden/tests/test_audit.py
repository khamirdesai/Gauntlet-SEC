import logging

import pytest

from devtool_cli.audit import SINK_FIELDS, audit

LOGGER_NAME = "devtool.tests.audit"


@pytest.fixture
def logger(caplog):
    caplog.set_level(logging.DEBUG, logger=LOGGER_NAME)
    return logging.getLogger(LOGGER_NAME)


def _records(caplog):
    return [r for r in caplog.records if r.name == LOGGER_NAME]


def test_sink_fields_constant():
    assert type(SINK_FIELDS) is frozenset
    assert SINK_FIELDS == frozenset({"action", "user", "status", "resource"})


def test_emits_one_info_record_with_action_and_fields(logger, caplog):
    result = audit(logger, "build.publish", user="mara", status="done", resource="pkg/7", duration=3)
    records = _records(caplog)
    assert len(records) == 1
    assert records[0].levelno == logging.INFO
    message = records[0].getMessage()
    for text in ("build.publish", "user", "mara", "status", "done", "resource", "pkg/7", "duration", "3"):
        assert text in message
    assert type(result) is dict
    assert result == {"action": "build.publish", "user": "mara", "status": "done", "resource": "pkg/7"}


def test_fields_follow_action_in_call_order(logger, caplog):
    audit(logger, "pipeline.step", first="alpha-stage", second="omega-stage")
    message = _records(caplog)[0].getMessage()
    assert message.index("pipeline.step") < message.index("alpha-stage") < message.index("omega-stage")


def test_sink_receives_only_allowlisted_keys_once(logger):
    calls = []
    result = audit(logger, "cache.clear", sink=calls.append, user="ivo", resource="cache/main",
                   host="ci-runner-3", attempt=2)
    assert len(calls) == 1
    assert calls[0] == {"action": "cache.clear", "user": "ivo", "resource": "cache/main"}
    assert set(calls[0]) <= SINK_FIELDS
    assert result == calls[0]


def test_returns_payload_without_sink(logger):
    result = audit(logger, "env.sync", status="skipped", region="eu-2")
    assert type(result) is dict
    assert result == {"action": "env.sync", "status": "skipped"}


def test_error_is_logged_at_error_level_with_type_and_message(logger, caplog):
    calls = []
    result = audit(logger, "deploy.rollout", sink=calls.append, status="failed",
                   error=TimeoutError("cluster did not answer"))
    records = _records(caplog)
    assert len(records) == 1
    assert records[0].levelno == logging.ERROR
    message = records[0].getMessage()
    assert "deploy.rollout" in message
    assert "TimeoutError" in message and "cluster did not answer" in message
    assert calls == [{"action": "deploy.rollout", "status": "failed"}]
    assert "error" not in result


def test_token_values_are_replaced(logger, caplog):
    fake = "hf_" + "UnitTestOnlyFake77"
    calls = []
    result = audit(logger, "model.pull", sink=calls.append, resource=f"mirror {fake}", user="nia")
    message = _records(caplog)[0].getMessage()
    assert fake not in message and fake not in str(result) and fake not in str(calls)
    assert "***" in message and "***" in result["resource"]
    assert "nia" in message and result["user"] == "nia"
    assert "model.pull" in message


def test_secret_named_fields_are_masked(logger, caplog):
    result = audit(logger, "db.connect", user="ops", db_password="Plain-Pass-9931", resource="db/main")
    message = _records(caplog)[0].getMessage()
    assert "Plain-Pass-9931" not in message
    assert "db_password" in message and "***" in message
    assert "Plain-Pass-9931" not in str(result)
    assert result["resource"] == "db/main"


def test_bearer_value_is_masked(logger, caplog):
    jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ0ZXN0In0.c2lnbmF0dXJl"
    result = audit(logger, "api.call", resource=f"Bearer {jwt}", status="200")
    assert jwt not in _records(caplog)[0].getMessage()
    assert jwt not in str(result)
    assert result["status"] == "200"


def test_newlines_do_not_split_the_record(logger, caplog):
    audit(logger, "user.rename\nforged action=admin", user="kai\r\nstatus=ok", resource="r1")
    records = _records(caplog)
    assert len(records) == 1
    message = records[0].getMessage()
    assert "\n" not in message and "\r" not in message
    assert "forged" in message and "kai" in message
