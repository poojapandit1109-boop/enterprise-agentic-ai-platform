"""Tests for deterministic workflow evaluation metrics."""

import json

import pytest
from pydantic import ValidationError

from src.evaluation.metrics import EvaluationMetrics, evaluate_workflows


def test_evaluate_successful_workflow():
    results = [{
        "workflow_status": "completed",
        "verification_result": {"output": {"status": "passed"}},
        "tool_results": [{"success": True}],
        "report_result": {"status": "completed", "output": {}},
    }]

    metrics = evaluate_workflows(results)

    assert metrics.total_tasks == 1
    assert metrics.task_completion_rate == 1.0
    assert metrics.verification_pass_rate == 1.0
    assert metrics.sql_execution_success_rate == 1.0
    assert metrics.report_generation_rate == 1.0


def test_evaluate_multiple_workflows():
    results = [
        {
            "workflow_status": "completed",
            "verification_result": {"output": {"status": "passed"}},
            "tool_results": [{"success": True}],
            "report_result": {"status": "completed", "output": {}},
        },
        {
            "workflow_status": "failed",
            "verification_result": {"output": {"status": "rejected"}},
            "tool_results": [{"success": False}],
        },
        {
            "workflow_status": "completed",
            "verification_result": {"output": {"status": "passed"}},
            "tool_results": [],
            "report_result": {"status": "completed", "output": {}},
        },
    ]

    metrics = evaluate_workflows(results)

    assert metrics.total_tasks == 3
    assert metrics.completed_tasks == 2
    assert metrics.task_completion_rate == pytest.approx(0.6667)
    assert metrics.verification_passed == 2
    assert metrics.verification_pass_rate == pytest.approx(0.6667)
    assert metrics.sql_execution_attempts == 2
    assert metrics.sql_execution_successes == 1
    assert metrics.sql_execution_success_rate == 0.5
    assert metrics.reports_generated == 2
    assert metrics.report_generation_rate == pytest.approx(0.6667)


def test_empty_workflow_results_return_zero_rates():
    metrics = evaluate_workflows([])

    assert metrics.total_tasks == 0
    assert metrics.task_completion_rate == 0.0
    assert metrics.verification_pass_rate == 0.0
    assert metrics.sql_execution_success_rate == 0.0
    assert metrics.report_generation_rate == 0.0


def test_workflow_without_optional_results_is_supported():
    metrics = evaluate_workflows([{"workflow_status": "failed"}])

    assert metrics.total_tasks == 1
    assert metrics.completed_tasks == 0
    assert metrics.verification_passed == 0
    assert metrics.sql_execution_attempts == 0
    assert metrics.reports_generated == 0


def test_invalid_workflow_collection_is_rejected():
    with pytest.raises(TypeError):
        evaluate_workflows("invalid")


def test_invalid_workflow_entry_is_rejected():
    with pytest.raises(TypeError):
        evaluate_workflows([None])


def test_invalid_tool_results_are_rejected():
    with pytest.raises(TypeError):
        evaluate_workflows([{"tool_results": "invalid"}])


def test_invalid_tool_result_entry_is_rejected():
    with pytest.raises(TypeError):
        evaluate_workflows([{"tool_results": [None]}])


def test_metrics_reject_inconsistent_counts():
    with pytest.raises(ValidationError):
        EvaluationMetrics(
            total_tasks=2,
            completed_tasks=3,
            verification_passed=0,
            sql_execution_attempts=0,
            sql_execution_successes=0,
            reports_generated=0,
        )


def test_summary_is_json_serializable():
    metrics = evaluate_workflows([{"workflow_status": "completed"}])
    summary = metrics.to_summary()

    assert summary["task_completion_rate"] == 1.0
    assert json.loads(json.dumps(summary)) == summary

def test_explicit_sql_counters_ignore_preflight_tool_results():
    results = [{
        "workflow_status": "completed",
        "tool_results": [
            {"success": False, "error": "Verification rejected"},
            {"success": True},
        ],
        "sql_execution_attempt_count": 1,
        "sql_execution_success_count": 0,
    }]

    metrics = evaluate_workflows(results)

    assert metrics.sql_execution_attempts == 1
    assert metrics.sql_execution_successes == 0
    assert metrics.sql_execution_success_rate == 0.0


def test_explicit_sql_counters_override_tool_result_counts():
    results = [{
        "tool_results": [
            {"success": True},
            {"success": True},
            {"success": False},
        ],
        "sql_execution_attempt_count": 2,
        "sql_execution_success_count": 1,
    }]

    metrics = evaluate_workflows(results)

    assert metrics.sql_execution_attempts == 2
    assert metrics.sql_execution_successes == 1
    assert metrics.sql_execution_success_rate == 0.5


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("sql_execution_attempt_count", -1),
        ("sql_execution_attempt_count", True),
        ("sql_execution_attempt_count", 1.5),
        ("sql_execution_attempt_count", "1"),
        ("sql_execution_success_count", -1),
        ("sql_execution_success_count", True),
        ("sql_execution_success_count", 1.5),
        ("sql_execution_success_count", "1"),
    ],
)
def test_invalid_explicit_sql_counters_are_rejected(field, value):
    result = {
        "sql_execution_attempt_count": 1,
        "sql_execution_success_count": 0,
    }
    result[field] = value

    with pytest.raises(ValueError, match="non-negative integer"):
        evaluate_workflows([result])


def test_sql_success_count_cannot_exceed_attempt_count():
    results = [{
        "sql_execution_attempt_count": 1,
        "sql_execution_success_count": 2,
    }]

    with pytest.raises(ValidationError):
        evaluate_workflows(results)


@pytest.mark.parametrize(
    "result",
    [
        {"sql_execution_attempt_count": 1},
        {"sql_execution_success_count": 1},
    ],
)
def test_partial_explicit_sql_counters_are_rejected(result):
    with pytest.raises(ValueError, match="provided together"):
        evaluate_workflows([result])

def test_workflow_reliability_metrics():
    results = [
        {
            "workflow_status": "completed",
            "verification_result": {"output": {"status": "passed"}},
        },
        {
            "workflow_status": "failed",
            "verification_result": {"output": {"status": "rejected"}},
        },
        {
            "workflow_status": "needs_review",
            "verification_result": {"output": {"status": "needs_review"}},
        },
        {
            "workflow_status": "failed",
            "verification_result": {"output": {"status": "passed"}},
        },
    ]

    metrics = evaluate_workflows(results)

    assert metrics.failed_tasks == 2
    assert metrics.task_failure_rate == 0.5
    assert metrics.needs_review_tasks == 1
    assert metrics.task_needs_review_rate == 0.25

    assert metrics.verification_rejected == 1
    assert metrics.verification_rejection_rate == 0.25
    assert metrics.verification_needs_review == 1
    assert metrics.verification_needs_review_rate == 0.25


def test_workflow_and_verification_outcomes_are_independent():
    metrics = evaluate_workflows([
        {
            "workflow_status": "failed",
            "verification_result": {"output": {"status": "passed"}},
        },
        {
            "workflow_status": "completed",
            "verification_result": {"output": {"status": "rejected"}},
        },
    ])

    assert metrics.failed_tasks == 1
    assert metrics.verification_passed == 1
    assert metrics.verification_rejected == 1


def test_unknown_and_missing_statuses_do_not_increment_new_metrics():
    metrics = evaluate_workflows([
        {},
        {"workflow_status": "running"},
        {
            "workflow_status": "pending",
            "verification_result": {"output": {"status": "unknown"}},
        },
    ])

    assert metrics.failed_tasks == 0
    assert metrics.needs_review_tasks == 0
    assert metrics.verification_rejected == 0
    assert metrics.verification_needs_review == 0


def test_new_rates_return_zero_for_empty_workflows():
    metrics = evaluate_workflows([])

    assert metrics.task_failure_rate == 0.0
    assert metrics.task_needs_review_rate == 0.0
    assert metrics.verification_rejection_rate == 0.0
    assert metrics.verification_needs_review_rate == 0.0


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("failed_tasks", 2),
        ("needs_review_tasks", 2),
        ("verification_rejected", 2),
        ("verification_needs_review", 2),
    ],
)
def test_reliability_metrics_reject_counts_above_total(field, value):
    values = {
        "total_tasks": 1,
        "completed_tasks": 0,
        "failed_tasks": 0,
        "needs_review_tasks": 0,
        "verification_passed": 0,
        "verification_rejected": 0,
        "verification_needs_review": 0,
        "sql_execution_attempts": 0,
        "sql_execution_successes": 0,
        "reports_generated": 0,
    }
    values[field] = value

    with pytest.raises(ValidationError):
        EvaluationMetrics(**values)


def test_expanded_metrics_summary_is_json_serializable():
    metrics = evaluate_workflows([
        {
            "workflow_status": "failed",
            "verification_result": {"output": {"status": "rejected"}},
        },
        {
            "workflow_status": "needs_review",
            "verification_result": {"output": {"status": "needs_review"}},
        },
    ])

    summary = metrics.to_summary()

    assert summary["failed_tasks"] == 1
    assert summary["needs_review_tasks"] == 1
    assert summary["verification_rejected"] == 1
    assert summary["verification_needs_review"] == 1
    assert summary["task_failure_rate"] == 0.5
    assert summary["verification_rejection_rate"] == 0.5
    assert json.loads(json.dumps(summary)) == summary


@pytest.mark.parametrize(
    "field",
    ["verification_result", "report_result"],
)
@pytest.mark.parametrize("value", ["invalid", [], 42])
def test_invalid_nested_agent_result_sections_are_rejected(field, value):
    with pytest.raises(TypeError, match="must be a dictionary"):
        evaluate_workflows([{field: value}])


@pytest.mark.parametrize(
    ("field", "section"),
    [
        ("verification_result", {"output": "invalid"}),
        ("report_result", {"output": []}),
        ("verification_result", {"agent_name": 42}),
        ("report_result", {"status": 42}),
        ("verification_result", {"error": 42}),
        ("report_result", {"output": {"status": 42}}),
    ],
)
def test_invalid_nested_agent_result_fields_are_rejected(field, section):
    with pytest.raises(TypeError):
        evaluate_workflows([{field: section}])


def test_optional_agent_result_sections_accept_none():
    metrics = evaluate_workflows([
        {
            "verification_result": None,
            "report_result": None,
        }
    ])

    assert metrics.total_tasks == 1
    assert metrics.verification_passed == 0
    assert metrics.reports_generated == 0


def test_abbreviated_agent_result_sections_remain_supported():
    metrics = evaluate_workflows([
        {
            "verification_result": {"output": {"status": "passed"}},
            "report_result": {"status": "completed", "output": {}},
        }
    ])

    assert metrics.verification_passed == 1
    assert metrics.reports_generated == 1

