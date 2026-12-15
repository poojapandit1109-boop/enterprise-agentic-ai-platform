"""Integrated evaluation pipeline for agentic workflows."""

from typing import Any

from pydantic import BaseModel, ConfigDict

from src.evaluation.dataset import (
    EvaluationDatasetEntry,
    get_default_evaluation_dataset,
)
from src.evaluation.evaluator import (
    EvaluationReport,
    evaluate_expected_outcomes,
)
from src.evaluation.runner import (
    EvaluationRunResult,
    run_evaluation,
)


class DatasetEvaluationResult(BaseModel):
    """Combined execution and expected-outcome evaluation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    run_result: EvaluationRunResult
    evaluation_report: EvaluationReport

    def to_summary(self) -> dict[str, Any]:
        return {
            "execution_metrics": self.run_result.metrics.to_summary(),
            "expected_outcomes": self.evaluation_report.to_summary(),
            "execution_failed_case_ids": self.run_result.failed_case_ids,
            "evaluation_passed": (
                self.evaluation_report.failed_cases == 0
            ),
        }


def run_dataset_evaluation(
    dataset: list[EvaluationDatasetEntry] | None = None,
    graph: Any = None,
    allow_sql_execution: bool = False,
) -> DatasetEvaluationResult:
    """Execute a dataset and evaluate its expected workflow outcomes."""

    evaluation_dataset = (
        get_default_evaluation_dataset()
        if dataset is None
        else dataset
    )

    if not isinstance(evaluation_dataset, list):
        raise TypeError("Evaluation dataset must be a list.")

    for index, entry in enumerate(evaluation_dataset):
        if not isinstance(entry, EvaluationDatasetEntry):
            raise TypeError(
                "Evaluation dataset entry at index "
                f"{index} must be an EvaluationDatasetEntry."
            )

    workflow_run = run_evaluation(
        cases=[entry.case for entry in evaluation_dataset],
        graph=graph,
        allow_sql_execution=allow_sql_execution,
    )

    expected_report = evaluate_expected_outcomes(
        dataset=evaluation_dataset,
        workflow_results=workflow_run.workflow_results,
    )

    return DatasetEvaluationResult(
        run_result=workflow_run,
        evaluation_report=expected_report,
    )
