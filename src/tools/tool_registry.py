"""Secure execution gateway for registered agent tools."""

import logging
from collections.abc import Callable
from time import perf_counter
from types import MappingProxyType
from typing import Any

from src.security.tool_audit import record_tool_audit_event
from src.security.tool_metrics import ToolMetricsCollector
from src.security.tool_permissions import require_tool_permission

ToolFunction = Callable[..., Any]


def _safe_record_tool_audit_event(
    agent_name: object,
    tool_name: object,
    status: str,
    duration_ms: float,
    error_type: str | None = None,
) -> None:
    """Prevent audit infrastructure failures from affecting tool execution."""

    try:
        record_tool_audit_event(
            agent_name=agent_name,
            tool_name=tool_name,
            status=status,
            duration_ms=duration_ms,
            error_type=error_type,
        )
    except Exception:
        try:
            logging.getLogger(__name__).exception(
                "Tool execution audit recording failed."
            )
        except Exception:
            return


def _safe_record_tool_metric(
    collector: ToolMetricsCollector,
    agent_name: object,
    tool_name: object,
    status: str,
    duration_ms: float,
) -> None:
    """Prevent metrics infrastructure failures from affecting tool execution."""

    try:
        collector.record_execution(
            agent_name=agent_name,
            tool_name=tool_name,
            status=status,
            duration_ms=duration_ms,
        )
    except Exception:
        try:
            logging.getLogger(__name__).exception(
                "Tool execution metrics recording failed."
            )
        except Exception:
            return


class ToolRegistry:
    """Register tools and enforce agent permissions before execution."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolFunction] = {}
        self._metrics = ToolMetricsCollector()

    def register(
        self,
        tool_name: str,
        tool_function: ToolFunction,
    ) -> None:
        """Register a trusted tool implementation."""

        if not isinstance(tool_name, str) or not tool_name.strip():
            raise ValueError("Tool name must be a non-empty string.")

        if not callable(tool_function):
            raise TypeError("Tool implementation must be callable.")

        if tool_name in self._tools:
            raise ValueError(f"Tool '{tool_name}' is already registered.")

        self._tools[tool_name] = tool_function

    def execute(
        self,
        agent_name: str,
        tool_name: str,
        **kwargs: Any,
    ) -> Any:
        """Authorize, measure, audit, and execute a registered tool."""

        started_at = perf_counter()

        try:
            require_tool_permission(agent_name, tool_name)

        except PermissionError as exc:
            duration_ms = (perf_counter() - started_at) * 1000

            _safe_record_tool_audit_event(
                agent_name=agent_name,
                tool_name=tool_name,
                status="denied",
                duration_ms=duration_ms,
                error_type=type(exc).__name__,
            )
            _safe_record_tool_metric(
                self._metrics,
                agent_name,
                tool_name,
                "denied",
                duration_ms,
            )
            raise

        try:
            tool_function = self._tools.get(tool_name)

            if tool_function is None:
                raise LookupError(
                    f"Tool '{tool_name}' is not registered."
                )

            result = tool_function(**kwargs)

        except Exception as exc:
            duration_ms = (perf_counter() - started_at) * 1000

            _safe_record_tool_audit_event(
                agent_name=agent_name,
                tool_name=tool_name,
                status="failure",
                duration_ms=duration_ms,
                error_type=type(exc).__name__,
            )
            _safe_record_tool_metric(
                self._metrics,
                agent_name,
                tool_name,
                "failure",
                duration_ms,
            )
            raise

        duration_ms = (perf_counter() - started_at) * 1000

        _safe_record_tool_audit_event(
            agent_name=agent_name,
            tool_name=tool_name,
            status="success",
            duration_ms=duration_ms,
        )
        _safe_record_tool_metric(
            self._metrics,
            agent_name,
            tool_name,
            "success",
            duration_ms,
        )

        return result

    def is_registered(self, tool_name: str) -> bool:
        """Return whether a tool has been registered."""

        return (
            isinstance(tool_name, str)
            and tool_name in self._tools
        )

    @property
    def registered_tools(self) -> MappingProxyType:
        """Expose a read-only view of registered tool names."""

        return MappingProxyType(self._tools.copy())

    @property
    def metrics(self) -> dict[str, Any]:
        """Return an independent snapshot of tool execution metrics."""

        return self._metrics.snapshot()
