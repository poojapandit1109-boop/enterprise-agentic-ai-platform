"""Public evaluation package interface."""

from src.evaluation.dataset import (
    EvaluationDatasetEntry,
    ExpectedOutcome,
    get_default_evaluation_dataset,
)
from src.evaluation.evaluator import (
    CaseEvaluationResult,
    EvaluationReport,
    evaluate_expected_outcomes,
)
from src.evaluation.metrics import EvaluationMetrics, evaluate_workflows
from src.evaluation.pipeline import (
    DatasetEvaluationResult,
    run_dataset_evaluation,
)
from src.evaluation.runner import (
    EvaluationCase,
    EvaluationRunResult,
    run_evaluation,
)

__all__ = [
    "CaseEvaluationResult",
    "DatasetEvaluationResult",
    "EvaluationCase",
    "EvaluationDatasetEntry",
    "EvaluationMetrics",
    "EvaluationReport",
    "EvaluationRunResult",
    "ExpectedOutcome",
    "evaluate_expected_outcomes",
    "evaluate_workflows",
    "get_default_evaluation_dataset",
    "run_dataset_evaluation",
    "run_evaluation",
]
