"""Tests for the evaluation command-line interface."""

import json
from types import SimpleNamespace

from scripts import run_evaluation


def test_cli_creates_json_report(tmp_path, monkeypatch):
    output_file = tmp_path / "evaluation-report.json"

    summary = {
        "execution_metrics": {"total_tasks": 3},
        "expected_outcomes": {
            "total_cases": 3,
            "passed_cases": 3,
            "failed_cases": 0,
            "accuracy": 1.0,
            "failed_case_ids": [],
        },
        "execution_failed_case_ids": [],
        "evaluation_passed": True,
    }

    evaluation_mock = SimpleNamespace(
        to_summary=lambda: summary,
    )

    pipeline_mock = __import__("unittest.mock").mock.Mock(
        return_value=evaluation_mock
    )
    monkeypatch.setattr(
        run_evaluation,
        "run_dataset_evaluation",
        pipeline_mock,
    )
    monkeypatch.setattr(
        "sys.argv",
        ["run_evaluation", "--output", str(output_file)],
    )

    exit_code = run_evaluation.main()

    assert exit_code == 0
    pipeline_mock.assert_called_once_with()
    assert output_file.exists()

    saved_report = json.loads(
        output_file.read_text(encoding="utf-8")
    )

    assert saved_report == summary


def test_cli_returns_failure_when_evaluation_fails(
    tmp_path,
    monkeypatch,
):
    output_file = tmp_path / "failed-report.json"

    summary = {
        "execution_metrics": {"total_tasks": 3},
        "expected_outcomes": {
            "total_cases": 3,
            "passed_cases": 2,
            "failed_cases": 1,
            "accuracy": 0.6667,
            "failed_case_ids": ["research-001"],
        },
        "execution_failed_case_ids": [],
        "evaluation_passed": False,
    }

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
        ["run_evaluation", "--output", str(output_file)],
    )

    exit_code = run_evaluation.main()

    assert exit_code == 1
    assert output_file.exists()

    saved_report = json.loads(
        output_file.read_text(encoding="utf-8")
    )

    assert saved_report["evaluation_passed"] is False


def test_cli_uses_default_output_path(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)

    summary = {
        "execution_metrics": {},
        "expected_outcomes": {
            "total_cases": 0,
            "passed_cases": 0,
            "failed_cases": 0,
            "accuracy": 0.0,
            "failed_case_ids": [],
        },
        "execution_failed_case_ids": [],
        "evaluation_passed": True,
    }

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
        ["run_evaluation"],
    )

    exit_code = run_evaluation.main()

    report_path = tmp_path / "reports" / "evaluation-report.json"

    assert exit_code == 0
    assert report_path.exists()
