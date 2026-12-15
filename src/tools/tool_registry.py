"""Secure execution gateway for registered agent tools."""

import logging
from collections.abc import Callable
from time import perf_counter
from types import MappingProxyType
from typing import Any

from src.security.tool_audit import record_tool_audit_event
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
        logging.getLogger(__name__).exception(
            "Tool execution audit recording failed."
        )


class ToolRegistry:
    """Register tools and enforce agent permissions before execution."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolFunction] = {}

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
        """Authorize, audit, and execute a registered tool."""

        started_at = perf_counter()

        try:
            require_tool_permission(agent_name, tool_name)

        except PermissionError as exc:
            _safe_record_tool_audit_event(
                agent_name=agent_name,
                tool_name=tool_name,
                status="denied",
                duration_ms=(perf_counter() - started_at) * 1000,
                error_type=type(exc).__name__,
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
            _safe_record_tool_audit_event(
                agent_name=agent_name,
                tool_name=tool_name,
                status="failure",
                duration_ms=(perf_counter() - started_at) * 1000,
                error_type=type(exc).__name__,
            )
            raise

        _safe_record_tool_audit_event(
            agent_name=agent_name,
            tool_name=tool_name,
            status="success",
            duration_ms=(perf_counter() - started_at) * 1000,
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
