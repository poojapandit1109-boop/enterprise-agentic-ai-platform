"""Permission-controlled SQL execution for the LangGraph workflow."""

from sqlalchemy.exc import SQLAlchemyError

from src.orchestration.state import AgentState
from src.security.tool_output_validation import validate_sql_tool_output
from src.tools.registry_factory import build_tool_registry

DEFAULT_SQL_ALLOWED_TABLES = {"tasks", "agent_executions"}


def sql_tool_execution_node(
    state: AgentState,
    tool_registry=None,
) -> dict:
    """Execute a verified SQL query through the permission-controlled registry."""

    existing_results = state.get("tool_results", [])
    attempt_count = state.get("sql_execution_attempt_count", 0)
    success_count = state.get("sql_execution_success_count", 0)

    def failure(message: str, current_attempt_count: int) -> dict:
        return {
            "current_agent": "SQLToolExecutionAgent",
            "tool_results": existing_results
            + [{"success": False, "error": message}],
            "sql_execution_attempt_count": current_attempt_count,
            "sql_execution_success_count": success_count,
            "workflow_status": "failed",
            "errors": state.get("errors", []) + [message],
            "final_response": (
                state.get("final_response", "")
                + "\n\nSQL execution failed. "
                "No SQL results are being reported."
            ),
        }

    if not state.get("enable_sql_execution", False):
        return failure("SQL execution is disabled.", attempt_count)

    agent_results = state.get("agent_results", [])

    if not agent_results:
        return failure(
            "SQL execution requires a SQL Analyst result.",
            attempt_count,
        )

    specialist_result = agent_results[-1]

    if specialist_result.get("agent_name") != "SQLAnalystAgent":
        return failure(
            "Only SQLAnalystAgent can request read-only SQL execution.",
            attempt_count,
        )

    if specialist_result.get("status") != "completed":
        return failure(
            "SQL Analyst result must be completed before execution.",
            attempt_count,
        )

    verification_result = state.get("verification_result")

    if not verification_result:
        return failure(
            "SQL execution requires independent verification.",
            attempt_count,
        )

    verification_output = verification_result.get("output", {})

    if not isinstance(verification_output, dict):
        return failure("SQL verification output is invalid.", attempt_count)

    if verification_output.get("status") != "passed":
        return failure(
            "SQL execution requires passed verification.",
            attempt_count,
        )

    if verification_output.get("verified_agent") != "SQLAnalystAgent":
        return failure(
            "Verification does not identify SQLAnalystAgent.",
            attempt_count,
        )

    specialist_output = specialist_result.get("output", {})

    if not isinstance(specialist_output, dict):
        return failure("SQL Analyst output is invalid.", attempt_count)

    query = specialist_output.get("sql_query")

    if not isinstance(query, str) or not query.strip():
        return failure(
            "SQL Analyst did not provide a valid query.",
            attempt_count,
        )

    try:
        if tool_registry is None:
            allowed_tables = state.get(
                "allowed_tables",
                DEFAULT_SQL_ALLOWED_TABLES,
            )

            tool_registry = build_tool_registry(
                allowed_tables=set(allowed_tables)
            )

        # Count only actual tool invocations.
        attempt_count += 1

        execution_result = tool_registry.execute(
            agent_name="SQLAnalystAgent",
            tool_name="read_only_sql",
            query=query,
        )

        validated_result = validate_sql_tool_output(execution_result)

        row_count = validated_result["row_count"]
        truncated = validated_result["truncated"]
        success_count += 1

        return {
            "current_agent": "SQLToolExecutionAgent",
            "tool_results": existing_results + [validated_result],
            "sql_execution_attempt_count": attempt_count,
            "sql_execution_success_count": success_count,
            "workflow_status": "completed",
            "final_response": (
                state.get("final_response", "")
                + "\n\nSQL Tool Execution: "
                "Successfully executed the verified read-only query."
                + f"\nRows returned: {row_count}"
                + f"\nResults truncated: {truncated}"
            ),
        }

    except (
        PermissionError,
        LookupError,
        ValueError,
        TypeError,
        RuntimeError,
        ConnectionError,
        TimeoutError,
        SQLAlchemyError,
    ) as exc:
        return failure(
            f"SQL tool execution failed: {type(exc).__name__}",
            attempt_count,
        )


def route_after_sql_tool_execution(state: AgentState) -> str:
    """Continue to reporting only after successful SQL tool execution."""

    if state.get("workflow_status") != "completed":
        return "end"

    tool_results = state.get("tool_results", [])

    if not tool_results:
        return "end"

    if tool_results[-1].get("success") is not True:
        return "end"

    return "report_generator"
