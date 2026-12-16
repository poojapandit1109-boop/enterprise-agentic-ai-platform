import pytest
from pydantic import ValidationError

from src.evaluation.runner import (
    run_evaluation,
)


class FakeGraph:
    """A lightweight graph substitute for runner unit tests."""

    def __init__(self, results=None, exception=None):
        self.results = results or []
        self.exception = exception
        self.calls = []

    def invoke(self, state):
        self.calls.append(state)

        if self.exception is not None:
            raise self.exception

        return self.results[len(self.calls) - 1]


def successful_workflow_result():
    return {
        "workflow_status": "completed",
        "agent_results": [
            {
                "agent_name": "SQLAnalystAgent",
                "status": "completed",
            }
        ],
        "verification_result": {
            "output": {
                "status": "passed",
            }
        },
        "tool_results": [],
        "report_result": {
            "status": "completed",
            "output": {
                "report": "Test report",
            },
        },
    }


def make_case(case_id, user_task):
    return {
        "case_id": case_id,
        "input_state": {
            "user_task": user_task,
        },
    }


def test_runner_executes_multiple_cases_and_collects_metrics():
    graph = FakeGraph(
        results=[
            successful_workflow_result(),
            {
                "workflow_status": "needs_review",
                "agent_results": [],
                "errors": [],
            },
        ]
    )

    cases = [
        make_case("case-001", "Analyze quarterly revenue"),
        make_case("case-002", "Research market trends"),
    ]

    result = run_evaluation(cases, graph=graph)

    assert len(graph.calls) == 2
    assert result.metrics.total_tasks == 2
    assert result.metrics.completed_tasks == 1
    assert result.workflow_results[0]["case_id"] == "case-001"
    assert result.workflow_results[1]["case_id"] == "case-002"
    assert result.failed_case_ids == []


def test_runner_adds_safe_default_state_values():
    graph = FakeGraph(results=[successful_workflow_result()])

    run_evaluation(
        [make_case("case-001", "Analyze quarterly revenue")],
        graph=graph,
    )

    state = graph.calls[0]

    assert state["enable_sql_execution"] is False
    assert state["agent_results"] == []
    assert state["errors"] == []


def test_runner_does_not_mutate_original_case_input():
    case = make_case("case-001", "Analyze quarterly revenue")
    original_state = dict(case["input_state"])

    graph = FakeGraph(results=[successful_workflow_result()])

    run_evaluation([case], graph=graph)

    assert case["input_state"] == original_state


def test_runner_captures_execution_errors_and_continues():
    class PartiallyFailingGraph:
        def __init__(self):
            self.calls = []

        def invoke(self, state):
            self.calls.append(state)

            if len(self.calls) == 1:
                raise RuntimeError("Simulated workflow failure")

            return successful_workflow_result()

    graph = PartiallyFailingGraph()

    result = run_evaluation(
        [
            make_case("case-001", "First task"),
            make_case("case-002", "Second task"),
        ],
        graph=graph,
    )

    assert len(graph.calls) == 2
    assert result.workflow_results[0]["workflow_status"] == "failed"
    assert "Simulated workflow failure" in (
        result.workflow_results[0]["errors"][0]
    )
    assert result.workflow_results[1]["workflow_status"] == "completed"
    assert result.failed_case_ids == ["case-001"]


def test_runner_rejects_case_without_user_task():
    graph = FakeGraph()

    with pytest.raises(ValidationError):
        run_evaluation(
            [
                {
                    "case_id": "case-001",
                    "input_state": {},
                }
            ],
            graph=graph,
        )

    assert graph.calls == []


def test_runner_rejects_duplicate_case_ids():
    graph = FakeGraph()

    with pytest.raises(ValueError, match="must be unique"):
        run_evaluation(
            [
                make_case("duplicate", "First task"),
                make_case("duplicate", "Second task"),
            ],
            graph=graph,
        )

    assert graph.calls == []


def test_sql_execution_is_disabled_by_default():
    graph = FakeGraph()

    case = {
        "case_id": "case-001",
        "input_state": {
            "user_task": "Analyze quarterly revenue",
            "enable_sql_execution": True,
        },
    }

    with pytest.raises(ValueError, match="SQL execution is disabled"):
        run_evaluation([case], graph=graph)

    assert graph.calls == []


def test_sql_execution_requires_explicit_opt_in():
    graph = FakeGraph(results=[successful_workflow_result()])

    case = {
        "case_id": "case-001",
        "input_state": {
            "user_task": "Analyze quarterly revenue",
            "enable_sql_execution": True,
        },
    }

    result = run_evaluation(
        [case],
        graph=graph,
        allow_sql_execution=True,
    )

    assert graph.calls[0]["enable_sql_execution"] is True
    assert result.metrics.total_tasks == 1


def test_runner_rejects_non_dictionary_workflow_output():
    class InvalidOutputGraph:
        def invoke(self, state):
            return "invalid workflow output"

    result = run_evaluation(
        [make_case("case-001", "Analyze quarterly revenue")],
        graph=InvalidOutputGraph(),
    )

    assert result.workflow_results[0]["workflow_status"] == "failed"
    assert "must return a dictionary" in (
        result.workflow_results[0]["errors"][0]
    )


def test_runner_returns_empty_metrics_for_no_cases():
    graph = FakeGraph()

    result = run_evaluation([], graph=graph)

    assert result.metrics.total_tasks == 0
    assert result.workflow_results == []
    assert result.failed_case_ids == []
    assert result.to_summary()["workflow_results_count"] == 0


@pytest.mark.parametrize(
    "invalid_status",
    ["unknown", 123, None, True],
)
def test_runner_rejects_invalid_workflow_status(invalid_status):
    graph = FakeGraph(
        results=[
            {
                "workflow_status": invalid_status,
                "agent_results": [],
                "errors": [],
            }
        ]
    )

    result = run_evaluation(
        [make_case("case-001", "Analyze revenue")],
        graph=graph,
    )

    assert result.workflow_results[0]["workflow_status"] == "failed"
    assert "invalid workflow_status" in result.workflow_results[0]["errors"][0]
    assert result.failed_case_ids == ["case-001"]


@pytest.mark.parametrize(
    "invalid_errors",
    ["not-a-list", {}, [1], [None]],
)
def test_runner_rejects_invalid_workflow_errors(invalid_errors):
    graph = FakeGraph(
        results=[
            {
                "workflow_status": "completed",
                "errors": invalid_errors,
            }
        ]
    )

    result = run_evaluation(
        [make_case("case-001", "Analyze revenue")],
        graph=graph,
    )

    assert result.workflow_results[0]["workflow_status"] == "failed"
    assert "errors must be a list of strings" in (
        result.workflow_results[0]["errors"][0]
    )


@pytest.mark.parametrize(
    "invalid_agent_results",
    ["not-a-list", {}, ["not-a-dictionary"], [None]],
)
def test_runner_rejects_invalid_agent_results(invalid_agent_results):
    graph = FakeGraph(
        results=[
            {
                "workflow_status": "completed",
                "agent_results": invalid_agent_results,
            }
        ]
    )

    result = run_evaluation(
        [make_case("case-001", "Analyze revenue")],
        graph=graph,
    )

    assert result.workflow_results[0]["workflow_status"] == "failed"
    assert "agent_results must be a list of dictionaries" in (
        result.workflow_results[0]["errors"][0]
    )


def test_runner_continues_after_invalid_workflow_output():
    graph = FakeGraph(
        results=[
            {
                "workflow_status": "invalid",
                "agent_results": [],
            },
            successful_workflow_result(),
        ]
    )

    result = run_evaluation(
        [
            make_case("case-001", "First task"),
            make_case("case-002", "Second task"),
        ],
        graph=graph,
    )

    assert len(graph.calls) == 2
    assert result.workflow_results[0]["workflow_status"] == "failed"
    assert result.workflow_results[1]["workflow_status"] == "completed"
    assert result.failed_case_ids == ["case-001"]
    assert result.metrics.total_tasks == 2


def test_runner_accepts_optional_workflow_result_sections():
    graph = FakeGraph(
        results=[
            {
                "workflow_status": "completed",
            }
        ]
    )

    result = run_evaluation(
        [make_case("case-001", "Analyze revenue")],
        graph=graph,
    )

    assert result.workflow_results[0]["workflow_status"] == "completed"
    assert result.failed_case_ids == []


def test_runner_accepts_abbreviated_agent_results():
    graph = FakeGraph(
        results=[
            {
                "workflow_status": "completed",
                "agent_results": [
                    {
                        "agent_name": "ResearchAgent",
                        "status": "completed",
                    }
                ],
            }
        ]
    )

    result = run_evaluation(
        [make_case("case-001", "Research market trends")],
        graph=graph,
    )

    assert result.workflow_results[0]["workflow_status"] == "completed"
    assert result.metrics.completed_tasks == 1


def test_runner_classifies_only_failed_workflows_as_failed_cases():
    graph = FakeGraph(
        results=[
            {"workflow_status": "completed"},
            {"workflow_status": "needs_review"},
            {"workflow_status": "failed"},
        ]
    )

    result = run_evaluation(
        [
            make_case("completed-001", "Analyze revenue"),
            make_case("review-001", "Research market trends"),
            make_case("failed-001", "Analyze customer data"),
        ],
        graph=graph,
    )

    assert result.metrics.completed_tasks == 1
    assert result.metrics.needs_review_tasks == 1
    assert result.metrics.failed_tasks == 1
    assert result.failed_case_ids == ["failed-001"]

