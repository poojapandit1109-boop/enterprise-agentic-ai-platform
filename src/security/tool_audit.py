"""Structured, privacy-safe audit logging for tool executions."""

import json
import logging
import math
from datetime import UTC, datetime
from uuid import uuid4

AUDIT_LOGGER_NAME = "enterprise_agentic_ai.tool_audit"
MAX_AUDIT_IDENTIFIER_LENGTH = 128
MAX_AUDIT_ERROR_TYPE_LENGTH = 128

audit_logger = logging.getLogger(AUDIT_LOGGER_NAME)


def _safe_identifier(value: object) -> str:
    """Return a bounded identifier without exposing arbitrary objects."""

    if not isinstance(value, str):
        return "<invalid>"

    normalized = value.strip()

    if not normalized:
        return "<empty>"

    return normalized[:MAX_AUDIT_IDENTIFIER_LENGTH]


def create_tool_audit_event(
    agent_name: object,
    tool_name: object,
    status: str,
    duration_ms: float,
    error_type: str | None = None,
) -> dict:
    """Create a structured audit event without sensitive tool payloads."""

    if not isinstance(status, str) or status not in {
        "success",
        "failure",
        "denied",
    }:
        raise ValueError("Invalid tool audit status.")

    if isinstance(duration_ms, bool) or not isinstance(
        duration_ms,
        (int, float),
    ):
        raise TypeError("Audit duration must be a numeric value.")

    try:
        is_finite = math.isfinite(duration_ms)
    except (OverflowError, ValueError):
        is_finite = False

    if not is_finite:
        raise ValueError("Audit duration must be finite.")

    if duration_ms < 0:
        raise ValueError("Audit duration cannot be negative.")

    if error_type is not None:
        if not isinstance(error_type, str):
            raise TypeError("Audit error_type must be a string or None.")

        error_type = error_type.strip()[:MAX_AUDIT_ERROR_TYPE_LENGTH]

    return {
        "event_id": str(uuid4()),
        "event_type": "tool_execution",
        "timestamp": datetime.now(UTC).isoformat(),
        "agent_name": _safe_identifier(agent_name),
        "tool_name": _safe_identifier(tool_name),
        "status": status,
        "duration_ms": round(duration_ms, 3),
        "error_type": error_type,
    }


def record_tool_audit_event(
    agent_name: object,
    tool_name: object,
    status: str,
    duration_ms: float,
    error_type: str | None = None,
) -> None:
    """Write a privacy-safe structured tool execution audit event."""

    try:
        event = create_tool_audit_event(
            agent_name=agent_name,
            tool_name=tool_name,
            status=status,
            duration_ms=duration_ms,
            error_type=error_type,
        )

        message = json.dumps(
            event,
            sort_keys=True,
            separators=(",", ":"),
        )

        if status == "success":
            audit_logger.info(message)
        elif status == "denied":
            audit_logger.warning(message)
        else:
            audit_logger.error(message)

    except Exception:
        # Audit infrastructure must never change tool execution behavior.
        logging.getLogger(__name__).exception(
            "Failed to write tool execution audit event."
        )
