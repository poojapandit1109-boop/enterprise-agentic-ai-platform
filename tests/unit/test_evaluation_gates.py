"""Tests for evaluation release-quality gates."""

import pytest

from src.evaluation.gates import evaluate_release_gate

_DEFAULT_EXECUTION_FAILURES = object()


def make_summary(
    accuracy=1.0,
    evaluation_passed=True,
    execution_failed_case_ids=_DEFAULT_EXECUTION_FAILURES,
):
    return {
        "expected_outcomes": {
            "accuracy": accuracy,
        },
        "evaluation_passed": evaluation_passed,
        "execution_failed_case_ids": (
            []
            if execution_failed_case_ids is _DEFAULT_EXECUTION_FAILURES
            else execution_failed_case_ids
        ),
    }


def test_release_gate_passes_when_all_checks_pass():
    result = evaluate_release_gate(make_summary())

    assert result["passed"] is True
    assert result["accuracy_below_minimum"] is False
    assert result["regression_detected"] is False
    assert result["failure_reasons"] == []


def test_release_gate_fails_when_execution_fails():
    result = evaluate_release_gate(
        make_summary(execution_failed_case_ids=["case-001"]),
    )

    assert result["passed"] is False
    assert result["execution_failures_detected"] is True
    assert result["execution_failed_case_ids"] == ["case-001"]
    assert any(
        "case-001" in reason
        for reason in result["failure_reasons"]
    )


def test_release_gate_reports_multiple_execution_failures():
    result = evaluate_release_gate(
        make_summary(
            execution_failed_case_ids=["case-001", "case-002"],
        ),
    )

    assert result["passed"] is False
    assert result["execution_failures_detected"] is True
    assert result["execution_failed_case_ids"] == [
        "case-001",
        "case-002",
    ]


def test_release_gate_accepts_empty_execution_failure_list():
    result = evaluate_release_gate(make_summary())

    assert result["passed"] is True
    assert result["execution_failures_detected"] is False
    assert result["execution_failed_case_ids"] == []


def test_release_gate_rejects_missing_execution_failure_metadata():
    with pytest.raises(ValueError, match="execution_failed_case_ids"):
        evaluate_release_gate(
            {
                "expected_outcomes": {"accuracy": 1.0},
                "evaluation_passed": True,
            },
        )


@pytest.mark.parametrize(
    "execution_failed_case_ids",
    [None, "case-001", ("case-001",), 1],
)
def test_release_gate_rejects_invalid_execution_failure_list(
    execution_failed_case_ids,
):
    with pytest.raises(TypeError):
        evaluate_release_gate(
            make_summary(
                execution_failed_case_ids=execution_failed_case_ids,
            ),
        )


@pytest.mark.parametrize(
    "execution_failed_case_ids",
    [
        [""],
        ["   "],
        [" case-001"],
        ["case-001 "],
        ["case-001", "case-001"],
    ],
)
def test_release_gate_rejects_invalid_execution_failure_ids(
    execution_failed_case_ids,
):
    with pytest.raises(ValueError):
        evaluate_release_gate(
            make_summary(
                execution_failed_case_ids=execution_failed_case_ids,
            ),
        )


def test_release_gate_rejects_non_string_execution_failure_id():
    with pytest.raises(TypeError):
        evaluate_release_gate(
            make_summary(execution_failed_case_ids=["case-001", 123]),
        )


def test_release_gate_fails_when_accuracy_is_below_minimum():
    result = evaluate_release_gate(
        make_summary(accuracy=0.6667),
    )

    assert result["passed"] is False
    assert result["accuracy_below_minimum"] is True
    assert any(
        "below the minimum threshold" in reason
        for reason in result["failure_reasons"]
    )


def test_release_gate_fails_when_accuracy_regresses():
    comparison = {
        "trend": "regressed",
        "accuracy_change": -0.1,
    }

    result = evaluate_release_gate(
        make_summary(accuracy=0.9),
        comparison=comparison,
    )

    assert result["passed"] is False
    assert result["regression_detected"] is True
    assert "Evaluation accuracy regressed." in result["failure_reasons"]


def test_release_gate_passes_when_accuracy_improves():
    comparison = {
        "trend": "improved",
        "accuracy_change": 0.1,
    }

    result = evaluate_release_gate(
        make_summary(),
        comparison=comparison,
    )

    assert result["passed"] is True
    assert result["trend"] == "improved"


def test_release_gate_passes_when_accuracy_is_unchanged():
    comparison = {
        "trend": "unchanged",
        "accuracy_change": 0.0,
    }

    result = evaluate_release_gate(
        make_summary(),
        comparison=comparison,
    )

    assert result["passed"] is True
    assert result["trend"] == "unchanged"


def test_release_gate_fails_when_expected_outcomes_fail():
    result = evaluate_release_gate(
        make_summary(evaluation_passed=False),
    )

    assert result["passed"] is False
    assert (
        "Evaluation did not pass expected outcomes."
        in result["failure_reasons"]
    )


def test_release_gate_accepts_custom_minimum_accuracy():
    result = evaluate_release_gate(
        make_summary(accuracy=0.85),
        minimum_accuracy=0.85,
    )

    assert result["passed"] is True
    assert result["minimum_accuracy"] == 0.85


@pytest.mark.parametrize(
    "minimum_accuracy",
    [-0.1, 1.1, float("nan"), float("inf")],
)
def test_release_gate_rejects_invalid_minimum_accuracy(
    minimum_accuracy,
):
    with pytest.raises(ValueError):
        evaluate_release_gate(
            make_summary(),
            minimum_accuracy=minimum_accuracy,
        )


@pytest.mark.parametrize(
    "minimum_accuracy",
    [True, "0.8", None],
)
def test_release_gate_rejects_non_numeric_minimum_accuracy(
    minimum_accuracy,
):
    with pytest.raises(TypeError):
        evaluate_release_gate(
            make_summary(),
            minimum_accuracy=minimum_accuracy,
        )


@pytest.mark.parametrize(
    "accuracy",
    [-0.1, 1.1, float("nan"), float("inf")],
)
def test_release_gate_rejects_invalid_accuracy(accuracy):
    with pytest.raises(ValueError):
        evaluate_release_gate(
            make_summary(accuracy=accuracy),
        )


def test_release_gate_rejects_non_numeric_accuracy():
    with pytest.raises(TypeError):
        evaluate_release_gate(
            make_summary(accuracy="1.0"),
        )


def test_release_gate_rejects_invalid_summary():
    with pytest.raises(TypeError):
        evaluate_release_gate(None)


def test_release_gate_rejects_missing_expected_outcomes():
    with pytest.raises(TypeError):
        evaluate_release_gate(
            {"evaluation_passed": True},
        )


def test_release_gate_rejects_invalid_evaluation_status():
    with pytest.raises(TypeError):
        evaluate_release_gate(
            {
                "expected_outcomes": {"accuracy": 1.0},
                "evaluation_passed": "true",
            },
        )


def test_release_gate_rejects_invalid_comparison():
    with pytest.raises(TypeError):
        evaluate_release_gate(
            make_summary(),
            comparison="regressed",
        )


def test_release_gate_rejects_unknown_trend():
    with pytest.raises(ValueError):
        evaluate_release_gate(
            make_summary(),
            comparison={"trend": "unknown"},
        )


def test_release_gate_fails_for_multiple_violations():
    result = evaluate_release_gate(
        make_summary(
            accuracy=0.5,
            evaluation_passed=False,
        ),
        comparison={"trend": "regressed"},
    )

    assert result["passed"] is False
    assert len(result["failure_reasons"]) == 3
