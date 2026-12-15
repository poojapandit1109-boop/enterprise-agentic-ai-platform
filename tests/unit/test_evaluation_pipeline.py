"""Tests for the integrated evaluation pipeline."""

import pytest

from src.evaluation import get_default_evaluation_dataset
from src.evaluation.pipeline import (
    DatasetEvaluationResult,
    run_dataset_evaluation,
)


def test_default_dataset_evaluation_passes():
    result = run_dataset_evaluation()

    assert isinstance(result, DatasetEvaluationResult)
    assert result.evaluation_report.total_cases == 4
    assert result.evaluation_report.passed_cases == 4
    assert result.evaluation_report.failed_cases == 0
    assert result.evaluation_report.accuracy == 1.0


def test_default_dataset_evaluation_contains_all_cases():
    result = run_dataset_evaluation()

    case_ids = [
        item.case_id
        for item in result.evaluation_report.results
    ]

    assert case_ids == [
        "research-001",
        "sql-001",
        "python-001",
        "python-single-row-001",
    ]


def test_pipeline_summary_contains_execution_and_evaluation_metrics():
    result = run_dataset_evaluation()

    summary = result.to_summary()

    assert "execution_metrics" in summary
    assert "expected_outcomes" in summary
    assert "execution_failed_case_ids" in summary
    assert summary["evaluation_passed"] is True


def test_pipeline_reports_all_expected_outcomes():
    result = run_dataset_evaluation()

    for case_result in result.evaluation_report.results:
        assert case_result.passed is True
        assert case_result.mismatches == []


def test_custom_dataset_is_supported():
    dataset = get_default_evaluation_dataset()[:1]

    result = run_dataset_evaluation(dataset=dataset)

    assert result.evaluation_report.total_cases == 1
    assert result.evaluation_report.passed_cases == 1
    assert result.evaluation_report.accuracy == 1.0


def test_empty_dataset_returns_empty_evaluation():
    result = run_dataset_evaluation(dataset=[])

    assert result.evaluation_report.total_cases == 0
    assert result.evaluation_report.passed_cases == 0
    assert result.evaluation_report.accuracy == 0.0


def test_none_dataset_uses_default_dataset():
    result = run_dataset_evaluation(dataset=None)

    assert result.evaluation_report.total_cases == 4
    assert result.evaluation_report.passed_cases == 4


@pytest.mark.parametrize(
    "dataset",
    [
        {},
        "invalid",
        123,
    ],
)
def test_invalid_dataset_type_is_rejected(dataset):
    with pytest.raises(TypeError):
        run_dataset_evaluation(dataset=dataset)


def test_sql_execution_is_disabled_by_default():
    dataset = get_default_evaluation_dataset()

    assert all(
        entry.case.input_state.get("enable_sql_execution", False)
        is False
        for entry in dataset
    )

    result = run_dataset_evaluation(dataset=dataset)

    assert result.evaluation_report.passed_cases == 4

@pytest.mark.parametrize(
    "entry",
    [
        None,
        {},
        "invalid",
        123,
    ],
)
def test_invalid_dataset_entry_is_rejected(entry):
    with pytest.raises(
        TypeError,
        match="index 0 must be an EvaluationDatasetEntry",
    ):
        run_dataset_evaluation(dataset=[entry])


def test_invalid_dataset_entry_reports_its_position():
    valid_entry = get_default_evaluation_dataset()[0]

    with pytest.raises(
        TypeError,
        match="index 1 must be an EvaluationDatasetEntry",
    ):
        run_dataset_evaluation(dataset=[valid_entry, None])

