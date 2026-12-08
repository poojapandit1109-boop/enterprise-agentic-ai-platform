"""Tests for persistent evaluation history and trend comparison."""

import json

import pytest

from src.evaluation.history import (
    compare_evaluation_runs,
    load_evaluation_history,
    record_evaluation,
)


def make_summary(accuracy, passed_cases, failed_cases):
    return {
        "execution_metrics": {"total_tasks": 3},
        "expected_outcomes": {
            "total_cases": passed_cases + failed_cases,
            "passed_cases": passed_cases,
            "failed_cases": failed_cases,
            "accuracy": accuracy,
            "failed_case_ids": [],
        },
        "execution_failed_case_ids": [],
        "evaluation_passed": failed_cases == 0,
    }


def test_load_history_returns_empty_list_when_file_missing(tmp_path):
    history_path = tmp_path / "evaluation-history.json"

    history = load_evaluation_history(history_path)

    assert history == []


def test_record_evaluation_creates_history_file(tmp_path):
    history_path = tmp_path / "reports" / "evaluation-history.json"
    summary = make_summary(1.0, 3, 0)

    entry = record_evaluation(summary, history_path)

    assert history_path.exists()
    assert entry["summary"] == summary
    assert "timestamp" in entry

    saved_history = json.loads(
        history_path.read_text(encoding="utf-8")
    )

    assert len(saved_history) == 1
    assert saved_history[0] == entry


def test_record_evaluation_preserves_previous_runs(tmp_path):
    history_path = tmp_path / "evaluation-history.json"

    first_summary = make_summary(0.6667, 2, 1)
    second_summary = make_summary(1.0, 3, 0)

    record_evaluation(first_summary, history_path)
    record_evaluation(second_summary, history_path)

    history = load_evaluation_history(history_path)

    assert len(history) == 2
    assert history[0]["summary"] == first_summary
    assert history[1]["summary"] == second_summary


def test_record_evaluation_rejects_invalid_summary(tmp_path):
    history_path = tmp_path / "evaluation-history.json"

    with pytest.raises(TypeError, match="dictionary"):
        record_evaluation("invalid", history_path)


def test_load_history_rejects_invalid_json(tmp_path):
    history_path = tmp_path / "evaluation-history.json"
    history_path.write_text("{invalid json", encoding="utf-8")

    with pytest.raises(ValueError, match="invalid JSON"):
        load_evaluation_history(history_path)


def test_load_history_rejects_non_list_json(tmp_path):
    history_path = tmp_path / "evaluation-history.json"
    history_path.write_text('{"runs": []}', encoding="utf-8")

    with pytest.raises(TypeError, match="JSON list"):
        load_evaluation_history(history_path)


def test_load_history_rejects_invalid_entry(tmp_path):
    history_path = tmp_path / "evaluation-history.json"
    history_path.write_text(
        json.dumps([{"timestamp": "2026-12-08"}]),
        encoding="utf-8",
    )

    with pytest.raises(TypeError, match="Invalid evaluation history entry"):
        load_evaluation_history(history_path)


def test_compare_evaluation_runs_detects_improvement():
    previous = make_summary(0.6667, 2, 1)
    current = make_summary(1.0, 3, 0)

    comparison = compare_evaluation_runs(previous, current)

    assert comparison == {
        "trend": "improved",
        "previous_accuracy": 0.6667,
        "current_accuracy": 1.0,
        "accuracy_change": 0.3333,
        "passed_cases_change": 1,
        "failed_cases_change": -1,
    }


def test_compare_evaluation_runs_detects_regression():
    previous = make_summary(1.0, 3, 0)
    current = make_summary(0.6667, 2, 1)

    comparison = compare_evaluation_runs(previous, current)

    assert comparison["trend"] == "regressed"
    assert comparison["accuracy_change"] == -0.3333
    assert comparison["passed_cases_change"] == -1
    assert comparison["failed_cases_change"] == 1


def test_compare_evaluation_runs_detects_unchanged_accuracy():
    previous = make_summary(1.0, 3, 0)
    current = make_summary(1.0, 3, 0)

    comparison = compare_evaluation_runs(previous, current)

    assert comparison["trend"] == "unchanged"
    assert comparison["accuracy_change"] == 0.0


@pytest.mark.parametrize(
    "previous,current",
    [
        ("invalid", make_summary(1.0, 3, 0)),
        (make_summary(1.0, 3, 0), "invalid"),
        ({}, make_summary(1.0, 3, 0)),
        (make_summary(1.0, 3, 0), {}),
    ],
)
def test_compare_evaluation_runs_rejects_invalid_summaries(
    previous,
    current,
):
    with pytest.raises((TypeError, ValueError)):
        compare_evaluation_runs(previous, current)


def test_compare_evaluation_runs_rejects_invalid_metric_types():
    previous = make_summary(1.0, 3, 0)
    current = make_summary(1.0, 3, 0)
    current["expected_outcomes"]["accuracy"] = True

    with pytest.raises(TypeError, match="metric type"):
        compare_evaluation_runs(previous, current)


def test_compare_evaluation_runs_rejects_missing_metrics():
    previous = make_summary(1.0, 3, 0)
    current = make_summary(1.0, 3, 0)
    del current["expected_outcomes"]["failed_cases"]

    with pytest.raises(ValueError, match="failed_cases"):
        compare_evaluation_runs(previous, current)

