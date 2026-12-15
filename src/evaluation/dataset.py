"""Reusable evaluation dataset with expected workflow outcomes."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from src.evaluation.runner import EvaluationCase


class ExpectedOutcome(BaseModel):
    """Expected results for an evaluation case."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    workflow_status: Literal["completed", "needs_review", "failed"]
    expected_agent: Literal[
        "ResearchAgent",
        "SQLAnalystAgent",
        "PythonAnalystAgent",
    ]
    verification_status: Literal["passed", "rejected", "needs_review"]
    report_status: Literal["completed", "needs_review", "failed"]


class EvaluationDatasetEntry(BaseModel):
    """An evaluation input paired with its expected outcome."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case: EvaluationCase
    expected: ExpectedOutcome


def get_default_evaluation_dataset() -> list[EvaluationDatasetEntry]:
    """Return the standard deterministic workflow evaluation dataset."""

    sample_records = [
        {"customer_id": 1, "monthly_spend": 100, "churned": 0},
        {"customer_id": 2, "monthly_spend": 200, "churned": 1},
        {"customer_id": 3, "monthly_spend": 300, "churned": 0},
        {"customer_id": 4, "monthly_spend": 400, "churned": 1},
    ]

    single_row_records = [
        {"customer_id": 5, "monthly_spend": 250, "churned": 0},
    ]

    return [
        EvaluationDatasetEntry(
            case=EvaluationCase(
                case_id="research-001",
                input_state={
                    "user_task": "Research market trends",
                    "agent_results": [],
                    "errors": [],
                },
            ),
            expected=ExpectedOutcome(
                workflow_status="needs_review",
                expected_agent="ResearchAgent",
                verification_status="needs_review",
                report_status="needs_review",
            ),
        ),
        EvaluationDatasetEntry(
            case=EvaluationCase(
                case_id="sql-001",
                input_state={
                    "user_task": "Analyze quarterly revenue",
                    "agent_results": [],
                    "errors": [],
                    "enable_sql_execution": False,
                },
            ),
            expected=ExpectedOutcome(
                workflow_status="completed",
                expected_agent="SQLAnalystAgent",
                verification_status="passed",
                report_status="completed",
            ),
        ),
        EvaluationDatasetEntry(
            case=EvaluationCase(
                case_id="python-001",
                input_state={
                    "user_task": "Calculate average customer churn",
                    "analysis_records": sample_records,
                    "agent_results": [],
                    "errors": [],
                },
            ),
            expected=ExpectedOutcome(
                workflow_status="needs_review",
                expected_agent="PythonAnalystAgent",
                verification_status="needs_review",
                report_status="needs_review",
            ),
        ),
        EvaluationDatasetEntry(
            case=EvaluationCase(
                case_id="python-single-row-001",
                input_state={
                    "user_task": "Calculate descriptive statistics for one customer",
                    "analysis_records": single_row_records,
                    "agent_results": [],
                    "errors": [],
                },
            ),
            expected=ExpectedOutcome(
                workflow_status="needs_review",
                expected_agent="PythonAnalystAgent",
                verification_status="needs_review",
                report_status="needs_review",
            ),
        ),
    ]
