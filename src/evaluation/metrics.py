"""Deterministic evaluation metrics for agentic workflows."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class EvaluationMetrics(BaseModel):
    """Validated metrics summarizing workflow evaluations."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    total_tasks: int = Field(ge=0)
    completed_tasks: int = Field(ge=0)
    verification_passed: int = Field(ge=0)
    sql_execution_attempts: int = Field(ge=0)
    sql_execution_successes: int = Field(ge=0)
    reports_generated: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_counts(self):
        if self.completed_tasks > self.total_tasks:
            raise ValueError("Completed tasks cannot exceed total tasks.")
        if self.verification_passed > self.total_tasks:
            raise ValueError("Verification passes cannot exceed total tasks.")
        if self.sql_execution_successes > self.sql_execution_attempts:
            raise ValueError("SQL successes cannot exceed attempts.")
        if self.reports_generated > self.total_tasks:
            raise ValueError("Reports cannot exceed total tasks.")
        return self

    @staticmethod
    def _rate(numerator: int, denominator: int) -> float:
        return round(numerator / denominator, 4) if denominator else 0.0

    @property
    def task_completion_rate(self) -> float:
        return self._rate(self.completed_tasks, self.total_tasks)

    @property
    def verification_pass_rate(self) -> float:
        return self._rate(self.verification_passed, self.total_tasks)

    @property
    def sql_execution_success_rate(self) -> float:
        return self._rate(
            self.sql_execution_successes,
            self.sql_execution_attempts,
        )

    @property
    def report_generation_rate(self) -> float:
        return self._rate(self.reports_generated, self.total_tasks)

    def to_summary(self) -> dict[str, Any]:
        return {
            "total_tasks": self.total_tasks,
            "completed_tasks": self.completed_tasks,
            "task_completion_rate": self.task_completion_rate,
            "verification_passed": self.verification_passed,
            "verification_pass_rate": self.verification_pass_rate,
            "sql_execution_attempts": self.sql_execution_attempts,
            "sql_execution_successes": self.sql_execution_successes,
            "sql_execution_success_rate": self.sql_execution_success_rate,
            "reports_generated": self.reports_generated,
            "report_generation_rate": self.report_generation_rate,
        }


def evaluate_workflows(
    workflow_results: list[dict[str, Any]],
) -> EvaluationMetrics:
    """Calculate deterministic metrics from workflow results."""

    if not isinstance(workflow_results, list):
        raise TypeError("Workflow results must be a list.")

    counts = {
        "total_tasks": len(workflow_results),
        "completed_tasks": 0,
        "verification_passed": 0,
        "sql_execution_attempts": 0,
        "sql_execution_successes": 0,
        "reports_generated": 0,
    }

    for index, result in enumerate(workflow_results):
        if not isinstance(result, dict):
            raise TypeError(
                f"Workflow result at index {index} must be a dictionary."
            )

        if result.get("workflow_status") == "completed":
            counts["completed_tasks"] += 1

        verification = result.get("verification_result")
        if isinstance(verification, dict):
            output = verification.get("output")
            if isinstance(output, dict) and output.get("status") == "passed":
                counts["verification_passed"] += 1

        tool_results = result.get("tool_results", [])
        if tool_results is None:
            tool_results = []

        if not isinstance(tool_results, list):
            raise TypeError(
                f"Workflow result at index {index} has invalid tool_results."
            )

        for tool_result in tool_results:
            if not isinstance(tool_result, dict):
                raise TypeError(
                    f"Workflow result at index {index} has an invalid tool result."
                )
            counts["sql_execution_attempts"] += 1
            if tool_result.get("success") is True:
                counts["sql_execution_successes"] += 1

        report = result.get("report_result")
        if (
            isinstance(report, dict)
            and report.get("status") == "completed"
            and isinstance(report.get("output"), dict)
        ):
            counts["reports_generated"] += 1

    return EvaluationMetrics(**counts)
