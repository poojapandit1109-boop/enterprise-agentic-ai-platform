import pytest
from pydantic import ValidationError

from src.evaluation.dataset import (
    EvaluationDatasetEntry,
    get_default_evaluation_dataset,
)
from src.evaluation.evaluator import (
    EvaluationReport,
    evaluate_expected_outcomes,
)


def make_workflow_result(entry: EvaluationDatasetEntry) -> dict:
    """Build a synthetic workflow result matching one dataset entry."""

    return {
        "case_id": entry.case.case_id,
        "workflow_status": entry.expected.workflow_status,
        "agent_results": [
            {"agent_name": entry.expected.expected_agent}
        ],
        "verification_result": {
            "output": {
                "status": entry.expected.verification_status
            }
        },
        "report_result": {
            "status": entry.expected.report_status
        },
    }


def test_default_dataset_contains_four_unique_cases():
    dataset = get_default_evaluation_dataset()

    assert len(dataset) == 4
    assert len({entry.case.case_id for entry in dataset}) == 4
    assert {
        entry.case.case_id for entry in dataset
    } == {"research-001", "sql-001", "python-001", "python-single-row-001"}


def test_all_expected_outcomes_pass_regardless_of_result_order():
    dataset = get_default_evaluation_dataset()
    workflow_results = [
        make_workflow_result(entry)
        for entry in reversed(dataset)
    ]

    report = evaluate_expected_outcomes(dataset, workflow_results)

    assert report.total_cases == 4
    assert report.passed_cases == 4
    assert report.failed_cases == 0
    assert report.accuracy == 1.0
    assert all(result.passed for result in report.results)


def test_mismatched_outcomes_are_reported():
    dataset = get_default_evaluation_dataset()
    workflow_results = [
        make_workflow_result(entry) for entry in dataset
    ]

    workflow_results[0]["workflow_status"] = "completed"

    report = evaluate_expected_outcomes(dataset, workflow_results)

    first_result = next(
        result
        for result in report.results
        if result.case_id == dataset[0].case.case_id
    )

    assert not first_result.passed
    assert first_result.checks["workflow_status"] is False
    assert first_result.mismatches == ["workflow_status"]
    assert report.failed_cases == 1
    assert report.accuracy == round(3 / 4, 4)


def test_missing_workflow_result_fails_that_case():
    dataset = get_default_evaluation_dataset()
    workflow_results = [
        make_workflow_result(entry) for entry in dataset[1:]
    ]

    report = evaluate_expected_outcomes(dataset, workflow_results)

    missing_result = next(
        result
        for result in report.results
        if result.case_id == dataset[0].case.case_id
    )

    assert not missing_result.passed
    assert all(value is False for value in missing_result.checks.values())
    assert len(missing_result.mismatches) == 4


def test_duplicate_dataset_case_ids_are_rejected():
    dataset = get_default_evaluation_dataset()

    with pytest.raises(ValueError, match="must be unique"):
        evaluate_expected_outcomes(
            [dataset[0], dataset[0]],
            [],
        )


def test_duplicate_workflow_result_case_ids_are_rejected():
    dataset = get_default_evaluation_dataset()
    result = make_workflow_result(dataset[0])

    with pytest.raises(ValueError, match="Duplicate workflow result"):
        evaluate_expected_outcomes(
            dataset,
            [result, result],
        )


def test_unexpected_workflow_result_case_id_is_rejected():
    dataset = get_default_evaluation_dataset()
    result = make_workflow_result(dataset[0])
    result["case_id"] = "unknown-001"

    with pytest.raises(ValueError, match="Unexpected workflow result"):
        evaluate_expected_outcomes(dataset, [result])


def test_invalid_workflow_result_type_is_rejected():
    dataset = get_default_evaluation_dataset()

    with pytest.raises(TypeError, match="must be a dictionary"):
        evaluate_expected_outcomes(dataset, ["invalid"])


def test_workflow_result_without_case_id_is_rejected():
    dataset = get_default_evaluation_dataset()

    with pytest.raises(ValueError, match="must contain a case_id"):
        evaluate_expected_outcomes(dataset, [{"workflow_status": "completed"}])


def test_empty_dataset_returns_zero_accuracy():
    report = evaluate_expected_outcomes([], [])

    assert report.total_cases == 0
    assert report.passed_cases == 0
    assert report.failed_cases == 0
    assert report.accuracy == 0.0
    assert report.results == []


def test_report_summary_contains_failed_case_ids():
    dataset = get_default_evaluation_dataset()
    workflow_results = [
        make_workflow_result(entry) for entry in dataset
    ]
    workflow_results[1]["report_result"]["status"] = "failed"

    report = evaluate_expected_outcomes(dataset, workflow_results)
    summary = report.to_summary()

    assert summary["total_cases"] == 4
    assert summary["passed_cases"] == 3
    assert summary["failed_cases"] == 1
    assert summary["failed_case_ids"] == ["sql-001"]


def test_evaluation_report_rejects_inconsistent_counts():
    with pytest.raises(ValidationError):
        EvaluationReport(
            total_cases=2,
            passed_cases=2,
            failed_cases=1,
            accuracy=1.0,
            results=[],
        )

def test_expected_outcome_accepts_rejected_verification_status():
    dataset = get_default_evaluation_dataset()
    expected = dataset[0].expected.model_dump()
    expected["verification_status"] = "rejected"

    updated = type(dataset[0].expected).model_validate(expected)

    assert updated.verification_status == "rejected"


def test_expected_outcome_rejects_failed_verification_status():
    dataset = get_default_evaluation_dataset()
    expected = dataset[0].expected.model_dump()
    expected["verification_status"] = "failed"

    with pytest.raises(ValidationError):
        type(dataset[0].expected).model_validate(expected)


def test_expected_outcome_preserves_failed_workflow_and_report_statuses():
    dataset = get_default_evaluation_dataset()
    expected = dataset[0].expected.model_dump()
    expected["workflow_status"] = "failed"
    expected["report_status"] = "failed"

    updated = type(dataset[0].expected).model_validate(expected)

    assert updated.workflow_status == "failed"
    assert updated.report_status == "failed"



