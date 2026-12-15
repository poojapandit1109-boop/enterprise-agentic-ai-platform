"""Deterministic evaluation metrics for agentic workflows."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class EvaluationMetrics(BaseModel):
    """Validated aggregate metrics for agentic workflow evaluation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    total_tasks: int = Field(ge=0)
    completed_tasks: int = Field(ge=0)
    failed_tasks: int = Field(ge=0)
    needs_review_tasks: int = Field(ge=0)
    verification_passed: int = Field(ge=0)
    verification_rejected: int = Field(ge=0)
    verification_needs_review: int = Field(ge=0)
    sql_execution_attempts: int = Field(ge=0)
    sql_execution_successes: int = Field(ge=0)
    reports_generated: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_counts(self):
        task_counts = (
            self.completed_tasks,
            self.failed_tasks,
            self.needs_review_tasks,
        )

        verification_counts = (
            self.verification_passed,
            self.verification_rejected,
            self.verification_needs_review,
        )

        if any(count > self.total_tasks for count in task_counts):
            raise ValueError("Workflow counts cannot exceed total tasks.")

        if any(count > self.total_tasks for count in verification_counts):
            raise ValueError("Verification counts cannot exceed total tasks.")

        if self.sql_execution_successes > self.sql_execution_attempts:
            raise ValueError(
                "SQL execution successes cannot exceed attempts."
            )

        if self.reports_generated > self.total_tasks:
            raise ValueError("Reports generated cannot exceed total tasks.")

        return self

    @staticmethod
    def _rate(numerator: int, denominator: int) -> float:
        return round(numerator / denominator, 4) if denominator else 0.0

    @property
    def task_completion_rate(self) -> float:
        return self._rate(self.completed_tasks, self.total_tasks)

    @property
    def task_failure_rate(self) -> float:
        return self._rate(self.failed_tasks, self.total_tasks)

    @property
    def task_needs_review_rate(self) -> float:
        return self._rate(self.needs_review_tasks, self.total_tasks)

    @property
    def verification_pass_rate(self) -> float:
        return self._rate(self.verification_passed, self.total_tasks)

    @property
    def verification_rejection_rate(self) -> float:
        return self._rate(self.verification_rejected, self.total_tasks)

    @property
    def verification_needs_review_rate(self) -> float:
        return self._rate(
            self.verification_needs_review,
            self.total_tasks,
        )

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
            "failed_tasks": self.failed_tasks,
            "needs_review_tasks": self.needs_review_tasks,
            "verification_passed": self.verification_passed,
            "verification_rejected": self.verification_rejected,
            "verification_needs_review": self.verification_needs_review,
            "sql_execution_attempts": self.sql_execution_attempts,
            "sql_execution_successes": self.sql_execution_successes,
            "reports_generated": self.reports_generated,
            "task_completion_rate": self.task_completion_rate,
            "task_failure_rate": self.task_failure_rate,
            "task_needs_review_rate": self.task_needs_review_rate,
            "verification_pass_rate": self.verification_pass_rate,
            "verification_rejection_rate": self.verification_rejection_rate,
            "verification_needs_review_rate": (
                self.verification_needs_review_rate
            ),
            "sql_execution_success_rate": self.sql_execution_success_rate,
            "report_generation_rate": self.report_generation_rate,
        }



def _validate_agent_result_section(
    result: dict[str, Any],
    field_name: str,
    workflow_index: int,
) -> None:
    """Validate the structure of an optional agent result section."""

    section = result.get(field_name)

    if section is None:
        return

    location = f"{field_name} at workflow index {workflow_index}"

    if not isinstance(section, dict):
        raise TypeError(f"{location} must be a dictionary.")

    if "agent_name" in section:
        agent_name = section["agent_name"]
        if not isinstance(agent_name, str) or not agent_name.strip():
            raise TypeError(f"{location}.agent_name must be a non-empty string.")

    if "status" in section and not isinstance(section["status"], str):
        raise TypeError(f"{location}.status must be a string.")

    if "output" in section and not isinstance(section["output"], dict):
        raise TypeError(f"{location}.output must be a dictionary.")

    if "error" in section:
        error = section["error"]
        if error is not None and not isinstance(error, str):
            raise TypeError(f"{location}.error must be a string or None.")

    output = section.get("output")
    if (
        isinstance(output, dict)
        and "status" in output
        and not isinstance(output["status"], str)
    ):
        raise TypeError(f"{location}.output.status must be a string.")


def evaluate_workflows(
    workflow_results: list[dict[str, Any]],
) -> EvaluationMetrics:
    """Calculate workflow metrics using explicit SQL counters when available."""

    if not isinstance(workflow_results, list):
        raise TypeError("Workflow results must be provided as a list.")

    counts = {
        "total_tasks": len(workflow_results),
        "completed_tasks": 0,
        "failed_tasks": 0,
        "needs_review_tasks": 0,
        "verification_passed": 0,
        "verification_rejected": 0,
        "verification_needs_review": 0,
        "sql_execution_attempts": 0,
        "sql_execution_successes": 0,
        "reports_generated": 0,
    }

    for index, result in enumerate(workflow_results):
        if not isinstance(result, dict):
            raise TypeError(
                f"Workflow result at index {index} must be a dictionary."
            )

        _validate_agent_result_section(
            result,
            "verification_result",
            index,
        )
        _validate_agent_result_section(
            result,
            "report_result",
            index,
        )

        workflow_status = result.get("workflow_status")

        if workflow_status == "completed":
            counts["completed_tasks"] += 1
        elif workflow_status == "failed":
            counts["failed_tasks"] += 1
        elif workflow_status == "needs_review":
            counts["needs_review_tasks"] += 1

        verification = result.get("verification_result")

        if isinstance(verification, dict):
            output = verification.get("output")

            if isinstance(output, dict):
                verification_status = output.get("status")

                if verification_status == "passed":
                    counts["verification_passed"] += 1
                elif verification_status == "rejected":
                    counts["verification_rejected"] += 1
                elif verification_status == "needs_review":
                    counts["verification_needs_review"] += 1

        tool_results = result.get("tool_results", [])

        if tool_results is None:
            tool_results = []

        if not isinstance(tool_results, list):
            raise TypeError(
                f"tool_results at workflow index {index} must be a list."
            )

        for tool_index, tool_result in enumerate(tool_results):
            if not isinstance(tool_result, dict):
                raise TypeError(
                    "Tool result at workflow index "
                    f"{index}, item {tool_index} must be a dictionary."
                )

        has_attempt_counter = "sql_execution_attempt_count" in result
        has_success_counter = "sql_execution_success_count" in result

        if has_attempt_counter != has_success_counter:
            raise ValueError(
                "SQL execution attempt and success counters "
                "must be provided together."
            )

        if has_attempt_counter:
            attempt_count = result["sql_execution_attempt_count"]
            success_count = result["sql_execution_success_count"]

            for name, value in (
                ("sql_execution_attempt_count", attempt_count),
                ("sql_execution_success_count", success_count),
            ):
                if (
                    isinstance(value, bool)
                    or not isinstance(value, int)
                    or value < 0
                ):
                    raise ValueError(
                        f"{name} must be a non-negative integer."
                    )

            counts["sql_execution_attempts"] += attempt_count
            counts["sql_execution_successes"] += success_count

        else:
            # Backward compatibility for legacy evaluation fixtures.
            counts["sql_execution_attempts"] += len(tool_results)
            counts["sql_execution_successes"] += sum(
                tool_result.get("success") is True
                for tool_result in tool_results
            )

        report = result.get("report_result")

        if isinstance(report, dict) and report.get("status") == "completed":
            output = report.get("output")

            if isinstance(output, dict):
                counts["reports_generated"] += 1

    return EvaluationMetrics(**counts)
