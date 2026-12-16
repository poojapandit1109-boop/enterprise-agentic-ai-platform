"""Thread-safe, bounded metrics collection for tool executions."""

from collections import Counter
from threading import Lock
from typing import Any

MAX_METRIC_IDENTIFIER_LENGTH = 128
MAX_METRIC_LABELS = 1000

VALID_STATUSES = frozenset({"success", "failure", "denied"})


def _normalize_identifier(value: object) -> str:
    """Return a bounded metric identifier."""

    if not isinstance(value, str):
        return "<invalid>"

    normalized = value.strip()

    if not normalized:
        return "<empty>"

    return normalized[:MAX_METRIC_IDENTIFIER_LENGTH]


class ToolMetricsCollector:
    """Collect bounded, thread-safe tool execution metrics."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._total_executions = 0
        self._total_duration_ms = 0.0
        self._min_duration_ms: float | None = None
        self._max_duration_ms = 0.0
        self._executions_by_tool: Counter[str] = Counter()
        self._executions_by_agent: Counter[str] = Counter()
        self._executions_by_status: Counter[str] = Counter()
        self._executions_by_tool_and_status: dict[
            str, Counter[str]
        ] = {}
        self._executions_by_agent_and_status: dict[
            str, Counter[str]
        ] = {}

    @staticmethod
    def _increment_bounded(
        counter: Counter[str],
        identifier: str,
    ) -> None:
        """Increment a counter without unbounded label growth."""

        if identifier in counter:
            counter[identifier] += 1
        elif len(counter) < MAX_METRIC_LABELS - 1:
            counter[identifier] = 1
        else:
            counter["<overflow>"] += 1

    @staticmethod
    def _increment_grouped_bounded(
        groups: dict[str, Counter[str]],
        identifier: str,
        status: str,
    ) -> None:
        """Record an outcome in a bounded identifier group."""

        group_name = identifier

        if group_name not in groups:
            if len(groups) < MAX_METRIC_LABELS - 1:
                groups[group_name] = Counter()
            else:
                group_name = "<overflow>"
                if group_name not in groups:
                    groups[group_name] = Counter()

        groups[group_name][status] += 1

    @staticmethod
    def _build_reliability_snapshot(
        groups: dict[str, Counter[str]],
    ) -> dict[str, dict[str, int | float]]:
        """Build independent per-identifier reliability metrics."""

        result: dict[str, dict[str, int | float]] = {}

        for identifier, outcomes in groups.items():
            total = sum(outcomes.values())
            successful = outcomes["success"]
            failed = outcomes["failure"]
            denied = outcomes["denied"]

            result[identifier] = {
                "total_executions": total,
                "successful_executions": successful,
                "failed_executions": failed,
                "denied_executions": denied,
                "success_rate": round(
                    successful / total * 100, 3
                ) if total else 0.0,
                "failure_rate": round(
                    failed / total * 100, 3
                ) if total else 0.0,
                "denied_rate": round(
                    denied / total * 100, 3
                ) if total else 0.0,
            }

        return result

    def record_execution(
        self,
        agent_name: object,
        tool_name: object,
        status: str,
        duration_ms: float,
    ) -> None:
        """Record one completed tool execution attempt."""

        if not isinstance(status, str) or status not in VALID_STATUSES:
            raise ValueError("Invalid tool execution status.")

        if isinstance(duration_ms, bool) or not isinstance(
            duration_ms, (int, float),
        ):
            raise TypeError("Execution duration must be numeric.")

        if not 0 <= duration_ms < float("inf"):
            raise ValueError("Execution duration must be finite and non-negative.")

        agent = _normalize_identifier(agent_name)
        tool = _normalize_identifier(tool_name)

        with self._lock:
            self._total_executions += 1
            self._total_duration_ms += duration_ms

            if (
                self._min_duration_ms is None
                or duration_ms < self._min_duration_ms
            ):
                self._min_duration_ms = duration_ms

            self._max_duration_ms = max(
                self._max_duration_ms,
                duration_ms,
            )

            self._increment_bounded(
                self._executions_by_tool,
                tool,
            )
            self._increment_bounded(
                self._executions_by_agent,
                agent,
            )
            self._increment_bounded(
                self._executions_by_status,
                status,
            )
            self._increment_grouped_bounded(
                self._executions_by_tool_and_status,
                tool,
                status,
            )
            self._increment_grouped_bounded(
                self._executions_by_agent_and_status,
                agent,
                status,
            )

    def snapshot(self) -> dict[str, Any]:
        """Return an independent snapshot of collected metrics."""

        with self._lock:
            total = self._total_executions

            return {
                "total_executions": total,
                "successful_executions": (
                    self._executions_by_status["success"]
                ),
                "failed_executions": (
                    self._executions_by_status["failure"]
                ),
                "denied_executions": (
                    self._executions_by_status["denied"]
                ),
                "success_rate": round(
                    self._executions_by_status["success"] / total * 100,
                    3,
                ) if total else 0.0,
                "failure_rate": round(
                    self._executions_by_status["failure"] / total * 100,
                    3,
                ) if total else 0.0,
                "denied_rate": round(
                    self._executions_by_status["denied"] / total * 100,
                    3,
                ) if total else 0.0,
                "total_duration_ms": round(
                    self._total_duration_ms,
                    3,
                ),
                "min_duration_ms": round(
                    self._min_duration_ms or 0.0,
                    3,
                ),
                "max_duration_ms": round(
                    self._max_duration_ms,
                    3,
                ),
                "average_duration_ms": round(
                    self._total_duration_ms / total,
                    3,
                ) if total else 0.0,
                "executions_by_tool": dict(
                    self._executions_by_tool,
                ),
                "executions_by_agent": dict(
                    self._executions_by_agent,
                ),
                "executions_by_status": dict(
                    self._executions_by_status,
                ),
                "reliability_by_tool": (
                    self._build_reliability_snapshot(
                        self._executions_by_tool_and_status,
                    )
                ),
                "reliability_by_agent": (
                    self._build_reliability_snapshot(
                        self._executions_by_agent_and_status,
                    )
                ),
            }
