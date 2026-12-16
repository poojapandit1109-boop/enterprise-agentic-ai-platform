"""Tests for bounded, thread-safe tool execution metrics."""

from concurrent.futures import ThreadPoolExecutor
from math import inf, nan

import pytest

from src.security.tool_metrics import (
    MAX_METRIC_IDENTIFIER_LENGTH,
    ToolMetricsCollector,
)


def test_empty_snapshot_has_zero_metrics():
    collector = ToolMetricsCollector()

    snapshot = collector.snapshot()

    assert snapshot["total_executions"] == 0
    assert snapshot["successful_executions"] == 0
    assert snapshot["failed_executions"] == 0
    assert snapshot["denied_executions"] == 0
    assert snapshot["success_rate"] == 0.0
    assert snapshot["failure_rate"] == 0.0
    assert snapshot["denied_rate"] == 0.0
    assert snapshot["total_duration_ms"] == 0.0
    assert snapshot["min_duration_ms"] == 0.0
    assert snapshot["max_duration_ms"] == 0.0
    assert snapshot["average_duration_ms"] == 0.0


def test_execution_metrics_are_recorded():
    collector = ToolMetricsCollector()

    collector.record_execution("SQLAnalystAgent", "read_only_sql", "success", 10.0)
    collector.record_execution("SQLAnalystAgent", "read_only_sql", "success", 20.0)
    collector.record_execution("ResearchAgent", "web_search", "failure", 30.0)
    collector.record_execution("ResearchAgent", "web_search", "denied", 5.0)

    snapshot = collector.snapshot()

    assert snapshot["total_executions"] == 4
    assert snapshot["successful_executions"] == 2
    assert snapshot["failed_executions"] == 1
    assert snapshot["denied_executions"] == 1
    assert snapshot["success_rate"] == 50.0
    assert snapshot["failure_rate"] == 25.0
    assert snapshot["denied_rate"] == 25.0
    assert snapshot["total_duration_ms"] == 65.0
    assert snapshot["min_duration_ms"] == 5.0
    assert snapshot["max_duration_ms"] == 30.0
    assert snapshot["average_duration_ms"] == 16.25
    assert snapshot["executions_by_tool"] == {
        "read_only_sql": 2,
        "web_search": 2,
    }
    assert snapshot["executions_by_agent"] == {
        "SQLAnalystAgent": 2,
        "ResearchAgent": 2,
    }
    assert snapshot["executions_by_status"] == {
        "success": 2,
        "failure": 1,
        "denied": 1,
    }


@pytest.mark.parametrize(
    "status",
    [None, 123, [], {}, "unknown"],
)
def test_invalid_status_is_rejected(status):
    collector = ToolMetricsCollector()

    with pytest.raises(ValueError, match="Invalid"):
        collector.record_execution("agent", "tool", status, 1.0)


@pytest.mark.parametrize(
    "duration",
    [True, False, "1.0", None],
)
def test_invalid_duration_type_is_rejected(duration):
    collector = ToolMetricsCollector()

    with pytest.raises(TypeError):
        collector.record_execution("agent", "tool", "success", duration)


@pytest.mark.parametrize("duration", [-1, nan, inf, -inf])
def test_invalid_duration_value_is_rejected(duration):
    collector = ToolMetricsCollector()

    with pytest.raises(ValueError):
        collector.record_execution("agent", "tool", "success", duration)


def test_integer_duration_is_accepted():
    collector = ToolMetricsCollector()

    collector.record_execution("agent", "tool", "success", 10)

    assert collector.snapshot()["total_duration_ms"] == 10.0


def test_identifiers_are_bounded():
    collector = ToolMetricsCollector()

    long_identifier = "a" * (MAX_METRIC_IDENTIFIER_LENGTH + 100)

    collector.record_execution(
        long_identifier,
        long_identifier,
        "success",
        1.0,
    )

    snapshot = collector.snapshot()

    assert long_identifier[:MAX_METRIC_IDENTIFIER_LENGTH] in (
        snapshot["executions_by_agent"]
    )
    assert len(next(iter(snapshot["executions_by_agent"]))) == (
        MAX_METRIC_IDENTIFIER_LENGTH
    )


def test_invalid_identifiers_are_normalized():
    collector = ToolMetricsCollector()

    collector.record_execution(None, "", "success", 1.0)

    snapshot = collector.snapshot()

    assert snapshot["executions_by_agent"] == {"<invalid>": 1}
    assert snapshot["executions_by_tool"] == {"<empty>": 1}


def test_metric_label_cardinality_is_bounded(monkeypatch):
    monkeypatch.setattr(
        "src.security.tool_metrics.MAX_METRIC_LABELS",
        2,
    )

    collector = ToolMetricsCollector()

    for index in range(5):
        collector.record_execution(
            f"agent-{index}",
            f"tool-{index}",
            "success",
            1.0,
        )

    snapshot = collector.snapshot()

    assert len(snapshot["executions_by_agent"]) <= 2
    assert len(snapshot["executions_by_tool"]) <= 2
    assert snapshot["executions_by_agent"]["<overflow>"] == 4
    assert snapshot["executions_by_tool"]["<overflow>"] == 4


def test_snapshot_is_independent_of_internal_state():
    collector = ToolMetricsCollector()

    collector.record_execution("agent", "tool", "success", 5.0)

    first_snapshot = collector.snapshot()
    first_snapshot["executions_by_tool"]["tool"] = 999
    first_snapshot["executions_by_agent"]["agent"] = 999
    first_snapshot["executions_by_status"]["success"] = 999

    second_snapshot = collector.snapshot()

    assert second_snapshot["executions_by_tool"]["tool"] == 1
    assert second_snapshot["executions_by_agent"]["agent"] == 1
    assert second_snapshot["executions_by_status"]["success"] == 1


def test_concurrent_execution_updates_are_thread_safe():
    collector = ToolMetricsCollector()

    def record_batch():
        for _ in range(100):
            collector.record_execution(
                "SQLAnalystAgent",
                "read_only_sql",
                "success",
                2.0,
            )

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(lambda _: record_batch(), range(8)))

    snapshot = collector.snapshot()

    assert snapshot["total_executions"] == 800
    assert snapshot["successful_executions"] == 800
    assert snapshot["total_duration_ms"] == 1600.0
    assert snapshot["average_duration_ms"] == 2.0
    assert snapshot["executions_by_tool"]["read_only_sql"] == 800

def test_zero_duration_is_recorded_as_minimum():
    collector = ToolMetricsCollector()

    collector.record_execution("agent", "tool", "success", 0.0)
    collector.record_execution("agent", "tool", "success", 5.0)

    snapshot = collector.snapshot()

    assert snapshot["min_duration_ms"] == 0.0
    assert snapshot["max_duration_ms"] == 5.0


def test_minimum_and_maximum_duration_update_across_executions():
    collector = ToolMetricsCollector()

    for duration in [15.0, 3.0, 40.0, 8.0]:
        collector.record_execution(
            "agent",
            "tool",
            "success",
            duration,
        )

    snapshot = collector.snapshot()

    assert snapshot["min_duration_ms"] == 3.0
    assert snapshot["max_duration_ms"] == 40.0

def test_execution_rates_are_calculated_from_status_counts():
    collector = ToolMetricsCollector()

    for status in ["success", "success", "success", "failure", "denied"]:
        collector.record_execution("agent", "tool", status, 1.0)

    snapshot = collector.snapshot()

    assert snapshot["success_rate"] == 60.0
    assert snapshot["failure_rate"] == 20.0
    assert snapshot["denied_rate"] == 20.0

    assert (
        snapshot["success_rate"]
        + snapshot["failure_rate"]
        + snapshot["denied_rate"]
    ) == 100.0


def test_execution_rates_are_zero_when_no_executions_exist():
    snapshot = ToolMetricsCollector().snapshot()

    assert snapshot["success_rate"] == 0.0
    assert snapshot["failure_rate"] == 0.0
    assert snapshot["denied_rate"] == 0.0


def test_reliability_metrics_are_calculated_per_tool_and_agent():
    collector = ToolMetricsCollector()

    collector.record_execution("SQLAnalystAgent", "read_only_sql", "success", 1.0)
    collector.record_execution("SQLAnalystAgent", "read_only_sql", "failure", 1.0)
    collector.record_execution("SQLAnalystAgent", "read_only_sql", "denied", 1.0)
    collector.record_execution("ResearchAgent", "web_search", "success", 1.0)

    snapshot = collector.snapshot()

    assert snapshot["reliability_by_tool"]["read_only_sql"] == {
        "total_executions": 3,
        "successful_executions": 1,
        "failed_executions": 1,
        "denied_executions": 1,
        "success_rate": 33.333,
        "failure_rate": 33.333,
        "denied_rate": 33.333,
    }

    assert snapshot["reliability_by_tool"]["web_search"] == {
        "total_executions": 1,
        "successful_executions": 1,
        "failed_executions": 0,
        "denied_executions": 0,
        "success_rate": 100.0,
        "failure_rate": 0.0,
        "denied_rate": 0.0,
    }

    assert snapshot["reliability_by_agent"]["SQLAnalystAgent"] == {
        "total_executions": 3,
        "successful_executions": 1,
        "failed_executions": 1,
        "denied_executions": 1,
        "success_rate": 33.333,
        "failure_rate": 33.333,
        "denied_rate": 33.333,
    }

    assert snapshot["reliability_by_agent"]["ResearchAgent"][
        "success_rate"
    ] == 100.0


def test_reliability_metrics_are_empty_without_executions():
    snapshot = ToolMetricsCollector().snapshot()

    assert snapshot["reliability_by_tool"] == {}
    assert snapshot["reliability_by_agent"] == {}


def test_reliability_snapshots_are_independent():
    collector = ToolMetricsCollector()
    collector.record_execution("agent", "tool", "success", 1.0)

    first_snapshot = collector.snapshot()
    first_snapshot["reliability_by_tool"]["tool"]["success_rate"] = 0.0
    first_snapshot["reliability_by_agent"]["agent"]["total_executions"] = 999

    second_snapshot = collector.snapshot()

    assert second_snapshot["reliability_by_tool"]["tool"]["success_rate"] == 100.0
    assert second_snapshot["reliability_by_agent"]["agent"][
        "total_executions"
    ] == 1


def test_reliability_group_cardinality_is_bounded(monkeypatch):
    monkeypatch.setattr(
        "src.security.tool_metrics.MAX_METRIC_LABELS",
        2,
    )

    collector = ToolMetricsCollector()

    for index in range(5):
        collector.record_execution(
            f"agent-{index}",
            f"tool-{index}",
            "success",
            1.0,
        )

    snapshot = collector.snapshot()

    assert len(snapshot["reliability_by_tool"]) <= 2
    assert len(snapshot["reliability_by_agent"]) <= 2
    assert snapshot["reliability_by_tool"]["<overflow>"][
        "total_executions"
    ] == 4
    assert snapshot["reliability_by_agent"]["<overflow>"][
        "total_executions"
    ] == 4

