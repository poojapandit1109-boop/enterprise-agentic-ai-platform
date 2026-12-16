"""Tests for the evaluation command-line interface."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

from scripts import run_evaluation


def make_summary(
    accuracy=1.0,
    passed_cases=3,
    failed_cases=0,
):
    return {
        "execution_metrics": {"total_tasks": 3},
        "expected_outcomes": {
            "total_cases": 3,
            "passed_cases": passed_cases,
            "failed_cases": failed_cases,
            "accuracy": accuracy,
            "failed_case_ids": [],
        },
        "execution_failed_case_ids": [],
        "evaluation_passed": failed_cases == 0,
    }


def test_cli_creates_json_report(tmp_path, monkeypatch):
    output_file = tmp_path / "evaluation-report.json"
    history_file = tmp_path / "evaluation-history.json"
    summary = make_summary()

    evaluation_mock = SimpleNamespace(
        to_summary=lambda: summary,
    )

    pipeline_mock = Mock(return_value=evaluation_mock)
    monkeypatch.setattr(
        run_evaluation,
        "run_dataset_evaluation",
        pipeline_mock,
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "run_evaluation",
            "--output",
            str(output_file),
            "--history",
            str(history_file),
        ],
    )

    exit_code = run_evaluation.main()

    assert exit_code == 0
    pipeline_mock.assert_called_once_with()
    assert output_file.exists()
    assert history_file.exists()

    saved_report = json.loads(
        output_file.read_text(encoding="utf-8")
    )

    assert saved_report == summary


def test_cli_returns_failure_when_evaluation_fails(
    tmp_path,
    monkeypatch,
):
    output_file = tmp_path / "failed-report.json"
    history_file = tmp_path / "evaluation-history.json"
    summary = make_summary(0.6667, 2, 1)

    evaluation_mock = SimpleNamespace(
        to_summary=lambda: summary,
    )

    monkeypatch.setattr(
        run_evaluation,
        "run_dataset_evaluation",
        lambda: evaluation_mock,
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "run_evaluation",
            "--output",
            str(output_file),
            "--history",
            str(history_file),
        ],
    )

    exit_code = run_evaluation.main()

    assert exit_code == 1
    assert output_file.exists()
    assert history_file.exists()

    saved_report = json.loads(
        output_file.read_text(encoding="utf-8")
    )

    assert saved_report["evaluation_passed"] is False


def test_cli_uses_default_output_path(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)

    history_file = tmp_path / "custom-history.json"

    summary = make_summary()
    evaluation_mock = SimpleNamespace(
        to_summary=lambda: summary,
    )

    monkeypatch.setattr(
        run_evaluation,
        "run_dataset_evaluation",
        lambda: evaluation_mock,
    )
    monkeypatch.setattr(
        "sys.argv",
        ["run_evaluation", "--history", str(history_file)],
    )

    exit_code = run_evaluation.main()

    report_path = tmp_path / "reports" / "evaluation-report.json"

    assert exit_code == 0
    assert report_path.exists()
    assert history_file.exists()


def test_cli_records_runs_and_displays_trend(
    tmp_path,
    monkeypatch,
    capsys,
):
    output_file = tmp_path / "evaluation-report.json"
    history_file = tmp_path / "evaluation-history.json"

    summary = make_summary()
    evaluation_mock = SimpleNamespace(
        to_summary=lambda: summary,
    )

    monkeypatch.setattr(
        run_evaluation,
        "run_dataset_evaluation",
        lambda: evaluation_mock,
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "run_evaluation",
            "--output",
            str(output_file),
            "--history",
            str(history_file),
        ],
    )

    first_exit_code = run_evaluation.main()
    first_output = capsys.readouterr().out

    second_exit_code = run_evaluation.main()
    second_output = capsys.readouterr().out

    history = json.loads(
        history_file.read_text(encoding="utf-8")
    )

    assert first_exit_code == 0
    assert second_exit_code == 0
    assert "No previous run available" in first_output
    assert '"trend": "unchanged"' in second_output
    assert len(history) == 2

def test_cli_fails_when_accuracy_is_below_minimum(
    tmp_path,
    monkeypatch,
):
    output_file = tmp_path / "evaluation-report.json"
    history_file = tmp_path / "evaluation-history.json"

    summary = make_summary(
        accuracy=0.85,
        passed_cases=3,
        failed_cases=0,
    )

    evaluation_mock = SimpleNamespace(
        to_summary=lambda: summary,
    )

    monkeypatch.setattr(
        run_evaluation,
        "run_dataset_evaluation",
        lambda: evaluation_mock,
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "run_evaluation",
            "--output",
            str(output_file),
            "--history",
            str(history_file),
            "--min-accuracy",
            "0.90",
        ],
    )

    exit_code = run_evaluation.main()

    saved_report = json.loads(
        output_file.read_text(encoding="utf-8")
    )

    assert exit_code == 1
    assert saved_report["release_gate"]["passed"] is False
    assert saved_report["release_gate"]["accuracy_below_minimum"] is True
    assert history_file.exists()


def test_cli_fails_when_workflow_execution_fails(
    tmp_path,
    monkeypatch,
):
    output_file = tmp_path / "execution-failure-report.json"
    history_file = tmp_path / "evaluation-history.json"

    summary = make_summary()
    summary["execution_failed_case_ids"] = ["case-001"]

    evaluation_mock = SimpleNamespace(
        to_summary=lambda: summary,
    )

    monkeypatch.setattr(
        run_evaluation,
        "run_dataset_evaluation",
        lambda: evaluation_mock,
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "run_evaluation",
            "--output",
            str(output_file),
            "--history",
            str(history_file),
        ],
    )

    exit_code = run_evaluation.main()

    saved_report = json.loads(
        output_file.read_text(encoding="utf-8")
    )

    assert exit_code == 1
    assert saved_report["release_gate"]["passed"] is False
    assert (
        saved_report["release_gate"]["execution_failures_detected"]
        is True
    )
    assert (
        saved_report["release_gate"]["execution_failed_case_ids"]
        == ["case-001"]
    )
    assert history_file.exists()


def test_cli_fails_when_accuracy_regresses(
    tmp_path,
    monkeypatch,
):
    output_file = tmp_path / "evaluation-report.json"
    history_file = tmp_path / "evaluation-history.json"

    previous_summary = make_summary(accuracy=1.0)

    history_file.write_text(
        json.dumps(
            [
                {
                    "timestamp": "2026-12-08T10:00:00+00:00",
                    "summary": previous_summary,
                }
            ]
        ),
        encoding="utf-8",
    )

    current_summary = make_summary(accuracy=0.9)

    evaluation_mock = SimpleNamespace(
        to_summary=lambda: current_summary,
    )

    monkeypatch.setattr(
        run_evaluation,
        "run_dataset_evaluation",
        lambda: evaluation_mock,
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "run_evaluation",
            "--output",
            str(output_file),
            "--history",
            str(history_file),
        ],
    )

    exit_code = run_evaluation.main()

    saved_report = json.loads(
        output_file.read_text(encoding="utf-8")
    )

    assert exit_code == 1
    assert saved_report["release_gate"]["passed"] is False
    assert saved_report["release_gate"]["regression_detected"] is True
    assert saved_report["release_gate"]["trend"] == "regressed"
