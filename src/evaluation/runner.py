"""Reusable evaluation runner for agentic workflows."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.evaluation.metrics import EvaluationMetrics, evaluate_workflows
from src.orchestration.graph import agent_graph


class EvaluationCase(BaseModel):
    """A single test case used to evaluate an agent workflow."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str = Field(min_length=1)
    input_state: dict[str, Any]

    @model_validator(mode="after")
    def validate_input_state(self):
        user_task = self.input_state.get("user_task")

        if not isinstance(user_task, str) or not user_task.strip():
            raise ValueError(
                "Evaluation case input_state must contain a non-empty user_task."
            )

        sql_enabled = self.input_state.get("enable_sql_execution", False)

        if not isinstance(sql_enabled, bool):
            raise TypeError("enable_sql_execution must be a boolean.")

        return self


def _validate_workflow_output(result: dict[str, Any]) -> None:
    """Validate the basic structure of a workflow result."""

    valid_statuses = {
        "pending",
        "running",
        "completed",
        "failed",
        "needs_review",
    }

    if "workflow_status" in result:
        status = result["workflow_status"]
        if not isinstance(status, str) or status not in valid_statuses:
            raise ValueError("Workflow output contains an invalid workflow_status.")

    if "errors" in result:
        errors = result["errors"]
        if not isinstance(errors, list) or any(
            not isinstance(error, str) for error in errors
        ):
            raise TypeError("Workflow output errors must be a list of strings.")

    if "agent_results" in result:
        agent_results = result["agent_results"]
        if not isinstance(agent_results, list) or any(
            not isinstance(agent_result, dict)
            for agent_result in agent_results
        ):
            raise TypeError(
                "Workflow output agent_results must be a list of dictionaries."
            )


class EvaluationRunResult(BaseModel):
    """Aggregated output from an evaluation run."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    metrics: EvaluationMetrics
    workflow_results: list[dict[str, Any]]
    failed_case_ids: list[str]

    def to_summary(self) -> dict[str, Any]:
        return {
            "metrics": self.metrics.to_summary(),
            "failed_case_ids": self.failed_case_ids,
            "workflow_results_count": len(self.workflow_results),
        }


def run_evaluation(
    cases: list[EvaluationCase | dict[str, Any]],
    graph: Any = None,
    allow_sql_execution: bool = False,
) -> EvaluationRunResult:
    """Execute evaluation cases and calculate aggregate metrics."""

    if not isinstance(cases, list):
        raise TypeError("Evaluation cases must be provided as a list.")

    if not isinstance(allow_sql_execution, bool):
        raise TypeError("allow_sql_execution must be a boolean.")

    workflow = graph if graph is not None else agent_graph

    validated_cases = [
        case
        if isinstance(case, EvaluationCase)
        else EvaluationCase.model_validate(case)
        for case in cases
    ]

    case_ids = [case.case_id for case in validated_cases]

    if len(case_ids) != len(set(case_ids)):
        raise ValueError("Evaluation case IDs must be unique.")

    workflow_results = []
    failed_case_ids = []

    for case in validated_cases:
        state = dict(case.input_state)

        if state.get("enable_sql_execution", False) and not allow_sql_execution:
            raise ValueError(
                f"SQL execution is disabled for evaluation case '{case.case_id}'."
            )

        state.setdefault("enable_sql_execution", False)
        state.setdefault("agent_results", [])
        state.setdefault("errors", [])

        try:
            result = workflow.invoke(state)

            if not isinstance(result, dict):
                raise TypeError(
                    "Workflow invocation must return a dictionary."
                )

            result = dict(result)
            _validate_workflow_output(result)

        except Exception as exc:
            result = {
                "workflow_status": "failed",
                "errors": [
                    f"Workflow execution error: {type(exc).__name__}: {exc}"
                ],
            }

        result["case_id"] = case.case_id

        if result.get("workflow_status") != "completed":
            failed_case_ids.append(case.case_id)

        workflow_results.append(result)

    metrics = evaluate_workflows(workflow_results)

    return EvaluationRunResult(
        metrics=metrics,
        workflow_results=workflow_results,
        failed_case_ids=failed_case_ids,
    )
