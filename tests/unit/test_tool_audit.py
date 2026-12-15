"""Security and reliability tests for tool execution audit logging."""

import json
import logging
from datetime import UTC, datetime
from uuid import UUID

import pytest

from src.security.tool_audit import (
    AUDIT_LOGGER_NAME,
    create_tool_audit_event,
    record_tool_audit_event,
)
from src.tools.tool_registry import ToolRegistry


def test_audit_event_contains_required_fields():
    event = create_tool_audit_event(
        "SQLAnalystAgent",
        "read_only_sql",
        "success",
        12.5,
    )

    assert UUID(event["event_id"])
    assert event["event_type"] == "tool_execution"
    assert event["agent_name"] == "SQLAnalystAgent"
    assert event["tool_name"] == "read_only_sql"
    assert event["status"] == "success"
    assert event["duration_ms"] == 12.5
    assert event["error_type"] is None


def test_audit_event_timestamp_is_utc():
    event = create_tool_audit_event(
        "SQLAnalystAgent",
        "read_only_sql",
        "success",
        1.0,
    )

    timestamp = datetime.fromisoformat(event["timestamp"])

    assert timestamp.tzinfo is not None
    assert timestamp.utcoffset() == UTC.utcoffset(timestamp)


@pytest.mark.parametrize("status", ["success", "failure", "denied"])
def test_supported_audit_statuses_are_accepted(status):
    event = create_tool_audit_event(
        "SQLAnalystAgent",
        "read_only_sql",
        status,
        1.0,
    )

    assert event["status"] == status


def test_invalid_audit_status_is_rejected():
    with pytest.raises(ValueError):
        create_tool_audit_event(
            "SQLAnalystAgent",
            "read_only_sql",
            "unknown",
            1.0,
        )


def test_negative_duration_is_rejected():
    with pytest.raises(ValueError):
        create_tool_audit_event(
            "SQLAnalystAgent",
            "read_only_sql",
            "success",
            -1.0,
        )


def test_invalid_error_type_is_rejected():
    with pytest.raises(TypeError):
        create_tool_audit_event(
            "SQLAnalystAgent",
            "read_only_sql",
            "failure",
            1.0,
            error_type=123,
        )


def test_identifiers_are_bounded():
    event = create_tool_audit_event(
        "A" * 200,
        "B" * 200,
        "success",
        1.0,
    )

    assert len(event["agent_name"]) == 128
    assert len(event["tool_name"]) == 128


def test_non_string_identifiers_are_safely_normalized():
    event = create_tool_audit_event(
        None,
        123,
        "success",
        1.0,
    )

    assert event["agent_name"] == "<invalid>"
    assert event["tool_name"] == "<invalid>"


def test_successful_execution_emits_audit_event(caplog):
    registry = ToolRegistry()
    registry.register("read_only_sql", lambda query: {"success": True})

    with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER_NAME):
        result = registry.execute(
            "SQLAnalystAgent",
            "read_only_sql",
            query="SELECT secret_column FROM tasks",
        )

    assert result == {"success": True}

    events = [
        json.loads(record.message)
        for record in caplog.records
        if record.name == AUDIT_LOGGER_NAME
    ]

    assert len(events) == 1
    assert events[0]["status"] == "success"
    assert events[0]["agent_name"] == "SQLAnalystAgent"
    assert events[0]["tool_name"] == "read_only_sql"


def test_successful_execution_does_not_log_sensitive_parameters(caplog):
    registry = ToolRegistry()
    registry.register("read_only_sql", lambda query: {"rows": []})

    sensitive_query = "SELECT private_customer_data FROM customers"

    with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER_NAME):
        registry.execute(
            "SQLAnalystAgent",
            "read_only_sql",
            query=sensitive_query,
        )

    assert sensitive_query not in caplog.text
    assert "private_customer_data" not in caplog.text


def test_denied_execution_emits_warning_audit_event(caplog):
    registry = ToolRegistry()
    registry.register("read_only_sql", lambda: {"success": True})

    with caplog.at_level(
        logging.WARNING,
        logger=AUDIT_LOGGER_NAME,
    ), pytest.raises(PermissionError):
        registry.execute(
            "ResearchAgent",
            "read_only_sql",
        )

    events = [
        json.loads(record.message)
        for record in caplog.records
        if record.name == AUDIT_LOGGER_NAME
    ]

    assert len(events) == 1
    assert events[0]["status"] == "denied"
    assert events[0]["error_type"] == "PermissionError"

def test_tool_failure_emits_error_audit_event(caplog):
    registry = ToolRegistry()

    def failing_tool():
        raise RuntimeError("Sensitive internal error details")

    registry.register("read_only_sql", failing_tool)

    with caplog.at_level(logging.ERROR, logger=AUDIT_LOGGER_NAME), pytest.raises(
        RuntimeError,
        match="Sensitive internal error details",
    ):
        registry.execute(
            "SQLAnalystAgent",
            "read_only_sql",
        )

    events = [
        json.loads(record.message)
        for record in caplog.records
        if record.name == AUDIT_LOGGER_NAME
    ]

    assert len(events) == 1
    assert events[0]["status"] == "failure"
    assert events[0]["error_type"] == "RuntimeError"
    assert "Sensitive internal error details" not in caplog.text


def test_unregistered_tool_emits_failure_audit_event(caplog):
    registry = ToolRegistry()

    with caplog.at_level(
        logging.ERROR,
        logger=AUDIT_LOGGER_NAME,
    ), pytest.raises(LookupError):
        registry.execute(
            "SQLAnalystAgent",
            "read_only_sql",
        )

    events = [
        json.loads(record.message)
        for record in caplog.records
        if record.name == AUDIT_LOGGER_NAME
    ]

    assert len(events) == 1
    assert events[0]["status"] == "failure"
    assert events[0]["error_type"] == "LookupError"
def test_audit_logging_failure_does_not_break_tool_execution(monkeypatch):
    registry = ToolRegistry()
    registry.register("read_only_sql", lambda: {"success": True})

    def fail_audit(*args, **kwargs):
        raise RuntimeError("Audit backend unavailable")

    monkeypatch.setattr(
        "src.tools.tool_registry.record_tool_audit_event",
        fail_audit,
    )

    assert registry.execute(
        "SQLAnalystAgent",
        "read_only_sql",
    ) == {"success": True}


def test_record_audit_event_handles_logging_failure(monkeypatch):
    def fail_info(message):
        raise RuntimeError("Logging unavailable")

    monkeypatch.setattr(
        "src.security.tool_audit.audit_logger.info",
        fail_info,
    )

    record_tool_audit_event(
        "SQLAnalystAgent",
        "read_only_sql",
        "success",
        1.0,
    )

@pytest.mark.parametrize(
    "status",
    [None, 123, [], {}, "unknown"],
)
def test_invalid_status_types_and_values_are_rejected(status):
    with pytest.raises(ValueError, match="Invalid tool audit status"):
        create_tool_audit_event(
            "SQLAnalystAgent",
            "read_only_sql",
            status,
            1.0,
        )


@pytest.mark.parametrize(
    "duration",
    [float("nan"), float("inf"), float("-inf")],
)
def test_non_finite_duration_is_rejected(duration):
    with pytest.raises(ValueError, match="finite"):
        create_tool_audit_event(
            "SQLAnalystAgent",
            "read_only_sql",
            "success",
            duration,
        )


@pytest.mark.parametrize(
    "duration",
    [True, False, "1.0", None],
)
def test_invalid_duration_types_are_rejected(duration):
    with pytest.raises(TypeError, match="numeric"):
        create_tool_audit_event(
            "SQLAnalystAgent",
            "read_only_sql",
            "success",
            duration,
        )


def test_boolean_duration_is_rejected():
    with pytest.raises(TypeError):
        create_tool_audit_event(
            "SQLAnalystAgent",
            "read_only_sql",
            "success",
            True,
        )


def test_error_type_is_bounded():
    event = create_tool_audit_event(
        "SQLAnalystAgent",
        "read_only_sql",
        "failure",
        1.0,
        error_type="E" * 200,
    )

    assert len(event["error_type"]) == 128


def test_error_type_whitespace_is_normalized():
    event = create_tool_audit_event(
        "SQLAnalystAgent",
        "read_only_sql",
        "failure",
        1.0,
        error_type="  RuntimeError  ",
    )

    assert event["error_type"] == "RuntimeError"


def test_valid_integer_duration_is_accepted():
    event = create_tool_audit_event(
        "SQLAnalystAgent",
        "read_only_sql",
        "success",
        10,
    )

    assert event["duration_ms"] == 10.0
