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
