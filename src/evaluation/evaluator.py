"""Compare actual workflow results against expected evaluation outcomes."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.evaluation.dataset import EvaluationDatasetEntry


class CaseEvaluationResult(BaseModel):
    """Comparison results for one evaluation case."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str
    passed: bool
    checks: dict[str, bool]
    mismatches: list[str]


class EvaluationReport(BaseModel):
    """Aggregate expected-outcome evaluation report."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    total_cases: int = Field(ge=0)
    passed_cases: int = Field(ge=0)
    failed_cases: int = Field(ge=0)
    accuracy: float = Field(ge=0.0, le=1.0)
    results: list[CaseEvaluationResult]

    @model_validator(mode="after")
    def validate_counts(self):
        if self.passed_cases + self.failed_cases != self.total_cases:
            raise ValueError(
                "Passed and failed cases must equal total cases."
            )

        if len(self.results) != self.total_cases:
            raise ValueError(
                "The number of results must equal total cases."
            )

        return self

    def to_summary(self) -> dict[str, Any]:
        return {
            "total_cases": self.total_cases,
            "passed_cases": self.passed_cases,
            "failed_cases": self.failed_cases,
            "accuracy": self.accuracy,
            "failed_case_ids": [
                result.case_id
                for result in self.results
                if not result.passed
            ],
        }


def evaluate_expected_outcomes(
    dataset: list[EvaluationDatasetEntry],
    workflow_results: list[dict[str, Any]],
) -> EvaluationReport:
    """Compare workflow results with the dataset's expected outcomes."""

    if not isinstance(dataset, list):
        raise TypeError("Evaluation dataset must be a list.")

    if not isinstance(workflow_results, list):
        raise TypeError("Workflow results must be a list.")

    dataset_ids = [entry.case.case_id for entry in dataset]

    if len(dataset_ids) != len(set(dataset_ids)):
        raise ValueError("Evaluation dataset case IDs must be unique.")

    actual_by_id = {}

    for index, result in enumerate(workflow_results):
        if not isinstance(result, dict):
            raise TypeError(
                f"Workflow result at index {index} must be a dictionary."
            )

        case_id = result.get("case_id")

        if not isinstance(case_id, str) or not case_id:
            raise ValueError(
                f"Workflow result at index {index} must contain a case_id."
            )

        if case_id in actual_by_id:
            raise ValueError(
                f"Duplicate workflow result case ID: {case_id}"
            )

        actual_by_id[case_id] = result

    unexpected_ids = set(actual_by_id) - set(dataset_ids)

    if unexpected_ids:
        raise ValueError(
            f"Unexpected workflow result case IDs: {sorted(unexpected_ids)}"
        )

    evaluation_results = []

    for entry in dataset:
        case_id = entry.case.case_id
        expected = entry.expected
        actual = actual_by_id.get(case_id, {})

        agent_results = actual.get("agent_results", [])

        if not isinstance(agent_results, list):
            agent_results = []

        actual_agents = [
            item.get("agent_name")
            for item in agent_results
            if isinstance(item, dict)
        ]

        verification = actual.get("verification_result")
        verification_output = (
            verification.get("output", {})
            if isinstance(verification, dict)
            else {}
        )

        if not isinstance(verification_output, dict):
            verification_output = {}

        report = actual.get("report_result")

        actual_report_status = (
            report.get("status")
            if isinstance(report, dict)
            else None
        )

        checks = {
            "workflow_status": (
                actual.get("workflow_status") == expected.workflow_status
            ),
            "expected_agent": (
                actual_agents == [expected.expected_agent]
            ),
            "verification_status": (
                verification_output.get("status")
                == expected.verification_status
            ),
            "report_status": (
                actual_report_status == expected.report_status
            ),
        }

        mismatches = [
            check_name
            for check_name, passed in checks.items()
            if not passed
        ]

        evaluation_results.append(
            CaseEvaluationResult(
                case_id=case_id,
                passed=not mismatches,
                checks=checks,
                mismatches=mismatches,
            )
        )

    total_cases = len(evaluation_results)
    passed_cases = sum(
        result.passed for result in evaluation_results
    )
    failed_cases = total_cases - passed_cases

    accuracy = (
        round(passed_cases / total_cases, 4)
        if total_cases
        else 0.0
    )

    return EvaluationReport(
        total_cases=total_cases,
        passed_cases=passed_cases,
        failed_cases=failed_cases,
        accuracy=accuracy,
        results=evaluation_results,
    )
