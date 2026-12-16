"""Release-quality gates for agent evaluation runs."""

import math
from typing import Any


def evaluate_release_gate(
    summary: dict[str, Any],
    comparison: dict[str, Any] | None = None,
    minimum_accuracy: float = 0.80,
) -> dict[str, Any]:
    """Determine whether an evaluation run meets release-quality criteria."""

    if not isinstance(summary, dict):
        raise TypeError("Evaluation summary must be a dictionary.")

    if (
        isinstance(minimum_accuracy, bool)
        or not isinstance(minimum_accuracy, (int, float))
    ):
        raise TypeError("Minimum accuracy must be a number.")

    if not math.isfinite(minimum_accuracy) or not 0 <= minimum_accuracy <= 1:
        raise ValueError("Minimum accuracy must be between 0 and 1.")

    expected_outcomes = summary.get("expected_outcomes")

    if not isinstance(expected_outcomes, dict):
        raise TypeError("Expected outcomes must be a dictionary.")

    accuracy = expected_outcomes.get("accuracy")

    if isinstance(accuracy, bool) or not isinstance(accuracy, (int, float)):
        raise TypeError("Evaluation accuracy must be a number.")

    if not math.isfinite(accuracy) or not 0 <= accuracy <= 1:
        raise ValueError("Evaluation accuracy must be between 0 and 1.")

    evaluation_passed = summary.get("evaluation_passed")

    if not isinstance(evaluation_passed, bool):
        raise TypeError("Evaluation passed status must be a boolean.")

    if "execution_failed_case_ids" not in summary:
        raise ValueError(
            "Evaluation summary must include execution_failed_case_ids."
        )

    execution_failed_case_ids = summary["execution_failed_case_ids"]

    if not isinstance(execution_failed_case_ids, list):
        raise TypeError(
            "Execution failed case IDs must be a list."
        )

    if any(not isinstance(case_id, str) for case_id in execution_failed_case_ids):
        raise TypeError(
            "Every execution failed case ID must be a string."
        )

    if any(
        not case_id.strip() or case_id != case_id.strip()
        for case_id in execution_failed_case_ids
    ):
        raise ValueError(
            "Execution failed case IDs must be non-empty and trimmed."
        )

    if len(execution_failed_case_ids) != len(set(execution_failed_case_ids)):
        raise ValueError(
            "Execution failed case IDs must not contain duplicates."
        )

    execution_failures_detected = bool(execution_failed_case_ids)

    if comparison is not None:
        if not isinstance(comparison, dict):
            raise TypeError("Evaluation comparison must be a dictionary.")

        trend = comparison.get("trend")

        if trend not in {"improved", "regressed", "unchanged"}:
            raise ValueError("Invalid evaluation trend.")
    else:
        trend = None

    regression_detected = trend == "regressed"
    accuracy_below_minimum = accuracy < minimum_accuracy

    failure_reasons = []

    if not evaluation_passed:
        failure_reasons.append("Evaluation did not pass expected outcomes.")

    if accuracy_below_minimum:
        failure_reasons.append(
            f"Accuracy {accuracy:.4f} is below the minimum "
            f"threshold {minimum_accuracy:.4f}."
        )

    if regression_detected:
        failure_reasons.append("Evaluation accuracy regressed.")

    if execution_failures_detected:
        failure_reasons.append(
            "Workflow execution failures detected: "
            + ", ".join(execution_failed_case_ids)
            + "."
        )

    return {
        "passed": not failure_reasons,
        "minimum_accuracy": minimum_accuracy,
        "current_accuracy": accuracy,
        "accuracy_below_minimum": accuracy_below_minimum,
        "regression_detected": regression_detected,
        "execution_failures_detected": execution_failures_detected,
        "execution_failed_case_ids": execution_failed_case_ids,
        "trend": trend,
        "failure_reasons": failure_reasons,
    }
