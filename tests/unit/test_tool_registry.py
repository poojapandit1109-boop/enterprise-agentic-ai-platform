
from unittest.mock import Mock

import pytest

from src.tools.tool_registry import ToolRegistry


def test_register_tool_successfully() -> None:
    registry = ToolRegistry()

    registry.register("read_only_sql", lambda query: query)

    assert registry.is_registered("read_only_sql") is True


def test_authorized_agent_can_execute_registered_tool() -> None:
    registry = ToolRegistry()
    mock_tool = Mock(return_value={"result": "success"})

    registry.register("read_only_sql", mock_tool)

    result = registry.execute(
        "SQLAnalystAgent",
        "read_only_sql",
        query="SELECT 1",
    )

    assert result == {"result": "success"}
    mock_tool.assert_called_once_with(query="SELECT 1")


def test_unauthorized_agent_cannot_execute_tool() -> None:
    registry = ToolRegistry()
    mock_tool = Mock()

    registry.register("read_only_sql", mock_tool)

    with pytest.raises(PermissionError):
        registry.execute(
            "ResearchAgent",
            "read_only_sql",
            query="SELECT 1",
        )

    mock_tool.assert_not_called()


def test_unknown_agent_cannot_execute_tool() -> None:
    registry = ToolRegistry()
    mock_tool = Mock()

    registry.register("read_only_sql", mock_tool)

    with pytest.raises(PermissionError):
        registry.execute(
            "UnknownAgent",
            "read_only_sql",
            query="SELECT 1",
        )

    mock_tool.assert_not_called()


def test_unregistered_tool_is_rejected() -> None:
    registry = ToolRegistry()

    with pytest.raises(LookupError):
        registry.execute(
            "SQLAnalystAgent",
            "read_only_sql",
            query="SELECT 1",
        )


def test_duplicate_tool_registration_is_rejected() -> None:
    registry = ToolRegistry()

    registry.register("read_only_sql", lambda: "first")

    with pytest.raises(ValueError, match="already registered"):
        registry.register("read_only_sql", lambda: "second")


@pytest.mark.parametrize(
    "tool_name",
    [
        "",
        "   ",
    ],
)
def test_empty_tool_name_is_rejected(tool_name: str) -> None:
    registry = ToolRegistry()

    with pytest.raises(ValueError):
        registry.register(tool_name, lambda: None)


def test_non_callable_tool_is_rejected() -> None:
    registry = ToolRegistry()

    with pytest.raises(TypeError):
        registry.register("read_only_sql", "not_callable")


def test_registered_tools_view_is_read_only() -> None:
    registry = ToolRegistry()
    registry.register("read_only_sql", lambda: None)

    with pytest.raises(TypeError):
        registry.registered_tools["web_search"] = lambda: None


def test_registered_tools_contains_only_registered_names() -> None:
    registry = ToolRegistry()

    registry.register("read_only_sql", lambda: None)
    registry.register("web_search", lambda: None)

    assert set(registry.registered_tools) == {
        "read_only_sql",
        "web_search",
    }


def test_research_agent_can_execute_authorized_search_tool() -> None:
    registry = ToolRegistry()
    mock_tool = Mock(return_value={"results": []})

    registry.register("web_search", mock_tool)

    result = registry.execute(
        "ResearchAgent",
        "web_search",
        query="Enterprise AI security",
    )

    assert result == {"results": []}
    mock_tool.assert_called_once_with(
        query="Enterprise AI security"
    )

def test_successful_execution_updates_registry_metrics() -> None:
    registry = ToolRegistry()
    registry.register("read_only_sql", lambda: "success")

    result = registry.execute(
        "SQLAnalystAgent",
        "read_only_sql",
    )

    metrics = registry.metrics

    assert result == "success"
    assert metrics["total_executions"] == 1
    assert metrics["successful_executions"] == 1
    assert metrics["executions_by_tool"]["read_only_sql"] == 1
    assert metrics["executions_by_agent"]["SQLAnalystAgent"] == 1


def test_failed_execution_updates_registry_metrics() -> None:
    registry = ToolRegistry()

    def failing_tool():
        raise RuntimeError("Sensitive internal error")

    registry.register("read_only_sql", failing_tool)

    with pytest.raises(RuntimeError):
        registry.execute("SQLAnalystAgent", "read_only_sql")

    metrics = registry.metrics

    assert metrics["total_executions"] == 1
    assert metrics["failed_executions"] == 1
    assert metrics["executions_by_status"]["failure"] == 1


def test_permission_denial_updates_registry_metrics() -> None:
    registry = ToolRegistry()
    registry.register("read_only_sql", lambda: "success")

    with pytest.raises(PermissionError):
        registry.execute("ResearchAgent", "read_only_sql")

    metrics = registry.metrics

    assert metrics["total_executions"] == 1
    assert metrics["denied_executions"] == 1
    assert metrics["executions_by_status"]["denied"] == 1


def test_unregistered_tool_updates_failure_metrics() -> None:
    registry = ToolRegistry()

    with pytest.raises(LookupError):
        registry.execute("SQLAnalystAgent", "read_only_sql")

    metrics = registry.metrics

    assert metrics["total_executions"] == 1
    assert metrics["failed_executions"] == 1


def test_metrics_failure_does_not_break_tool_execution(
    monkeypatch,
) -> None:
    registry = ToolRegistry()
    registry.register("read_only_sql", lambda: "success")

    def failing_record_execution(**kwargs):
        raise RuntimeError("Metrics unavailable")

    monkeypatch.setattr(
        registry._metrics,
        "record_execution",
        failing_record_execution,
    )

    result = registry.execute(
        "SQLAnalystAgent",
        "read_only_sql",
    )

    assert result == "success"


def test_registry_instances_have_independent_metrics() -> None:
    first_registry = ToolRegistry()
    second_registry = ToolRegistry()

    first_registry.register("read_only_sql", lambda: "first")
    second_registry.register("read_only_sql", lambda: "second")

    first_registry.execute("SQLAnalystAgent", "read_only_sql")

    assert first_registry.metrics["total_executions"] == 1
    assert second_registry.metrics["total_executions"] == 0


def test_registry_metrics_snapshot_is_independent() -> None:
    registry = ToolRegistry()
    registry.register("read_only_sql", lambda: "success")

    registry.execute("SQLAnalystAgent", "read_only_sql")

    snapshot = registry.metrics
    snapshot["executions_by_tool"]["read_only_sql"] = 999

    assert registry.metrics["executions_by_tool"]["read_only_sql"] == 1


def test_registry_exposes_per_tool_and_agent_reliability_metrics():
    registry = ToolRegistry()

    registry.register("read_only_sql", lambda: "success")

    def failing_tool():
        raise RuntimeError("Expected test failure")

    registry.execute("SQLAnalystAgent", "read_only_sql")

    registry._tools["read_only_sql"] = failing_tool
    with pytest.raises(RuntimeError):
        registry.execute("SQLAnalystAgent", "read_only_sql")

    with pytest.raises(PermissionError):
        registry.execute("ResearchAgent", "read_only_sql")

    metrics = registry.metrics

    assert metrics["reliability_by_tool"]["read_only_sql"] == {
        "total_executions": 3,
        "successful_executions": 1,
        "failed_executions": 1,
        "denied_executions": 1,
        "success_rate": 33.333,
        "failure_rate": 33.333,
        "denied_rate": 33.333,
    }

    assert metrics["reliability_by_agent"]["SQLAnalystAgent"][
        "success_rate"
    ] == 50.0
    assert metrics["reliability_by_agent"]["SQLAnalystAgent"][
        "failure_rate"
    ] == 50.0
    assert metrics["reliability_by_agent"]["ResearchAgent"][
        "denied_rate"
    ] == 100.0
