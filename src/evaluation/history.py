"""Persistent history and trend comparison for agent evaluations."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DEFAULT_HISTORY_PATH = Path("reports/evaluation-history.json")


def load_evaluation_history(
    history_path: Path = DEFAULT_HISTORY_PATH,
) -> list[dict[str, Any]]:
    """Load previously recorded evaluation runs."""

    if not history_path.exists():
        return []

    try:
        history = json.loads(history_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Evaluation history contains invalid JSON: {history_path}"
        ) from exc

    if not isinstance(history, list):
        raise TypeError("Evaluation history must contain a JSON list.")

    for index, entry in enumerate(history):
        if not isinstance(entry, dict):
            raise TypeError(
                f"Invalid evaluation history entry at index {index}."
            )

        if (
            not isinstance(entry.get("timestamp"), str)
            or not isinstance(entry.get("summary"), dict)
        ):
            raise TypeError(
                f"Invalid evaluation history entry at index {index}."
            )

    return history


def record_evaluation(
    summary: dict[str, Any],
    history_path: Path = DEFAULT_HISTORY_PATH,
) -> dict[str, Any]:
    """Append one timestamped evaluation summary to persistent history."""

    if not isinstance(summary, dict):
        raise TypeError("Evaluation summary must be a dictionary.")

    history = load_evaluation_history(history_path)

    entry = {
        "timestamp": datetime.now(UTC).isoformat(timespec="seconds"),
        "summary": summary,
    }

    history.append(entry)

    history_path.parent.mkdir(parents=True, exist_ok=True)
    history_path.write_text(
        json.dumps(history, indent=4, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    return entry


def compare_evaluation_runs(
    previous_summary: dict[str, Any],
    current_summary: dict[str, Any],
) -> dict[str, Any]:
    """Compare expected-outcome metrics between two evaluation runs."""

    if not isinstance(previous_summary, dict):
        raise TypeError("Previous evaluation summary must be a dictionary.")

    if not isinstance(current_summary, dict):
        raise TypeError("Current evaluation summary must be a dictionary.")

    previous_outcomes = previous_summary.get("expected_outcomes")
    current_outcomes = current_summary.get("expected_outcomes")

    if not isinstance(previous_outcomes, dict):
        raise TypeError("Previous expected_outcomes must be a dictionary.")

    if not isinstance(current_outcomes, dict):
        raise TypeError("Current expected_outcomes must be a dictionary.")

    required_fields = ("accuracy", "passed_cases", "failed_cases")

    for field in required_fields:
        if field not in previous_outcomes or field not in current_outcomes:
            raise ValueError(
                f"Expected-outcome metrics must include '{field}'."
            )

        if (
            isinstance(previous_outcomes[field], bool)
            or not isinstance(previous_outcomes[field], (int, float))
        ):
            raise TypeError(f"Invalid previous metric type: {field}.")

        if (
            isinstance(current_outcomes[field], bool)
            or not isinstance(current_outcomes[field], (int, float))
        ):
            raise TypeError(f"Invalid current metric type: {field}.")

    accuracy_change = round(
        current_outcomes["accuracy"] - previous_outcomes["accuracy"],
        4,
    )

    if accuracy_change > 0:
        trend = "improved"
    elif accuracy_change < 0:
        trend = "regressed"
    else:
        trend = "unchanged"

    return {
        "trend": trend,
        "previous_accuracy": previous_outcomes["accuracy"],
        "current_accuracy": current_outcomes["accuracy"],
        "accuracy_change": accuracy_change,
        "passed_cases_change": (
            current_outcomes["passed_cases"]
            - previous_outcomes["passed_cases"]
        ),
        "failed_cases_change": (
            current_outcomes["failed_cases"]
            - previous_outcomes["failed_cases"]
        ),
    }
