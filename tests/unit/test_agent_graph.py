
import pytest

from src.orchestration.graph import (
    agent_graph,
    route_after_verification,
)
from src.orchestration.routing import supervisor_node

SAMPLE_RECORDS = [
    {"customer_id": 1, "monthly_spend": 100, "churned": 0},
    {"customer_id": 2, "monthly_spend": 200, "churned": 1},
    {"customer_id": 3, "monthly_spend": 300, "churned": 0},
    {"customer_id": 4, "monthly_spend": 400, "churned": 1},
]


@pytest.mark.parametrize(
    ("task", "expected_agent"),
    [
        ("Research market trends", "ResearchAgent"),
        ("Analyze quarterly revenue", "SQLAnalystAgent"),
        ("Calculate average customer churn", "PythonAnalystAgent"),
    ],
)
def test_supervisor_routes_to_expected_agent(task, expected_agent):
    result = supervisor_node({"user_task": task})

    assert result["next_agent"] == expected_agent
    assert result["workflow_status"] == "running"


@pytest.mark.parametrize(
    ("task", "expected_agent", "expected_status"),
    [
        (
            "Research market trends",
            "ResearchAgent",
            "needs_review",
        ),
        (
            "Analyze quarterly revenue",
            "SQLAnalystAgent",
            "completed",
        ),
        (
            "Calculate average customer churn",
            "PythonAnalystAgent",
            "needs_review",
        ),
    ],
)
def test_agent_graph_executes_expected_agent(
    task,
    expected_agent,
    expected_status,
):
    state = {
        "user_task": task,
        "agent_results": [],
        "errors": [],
    }

    if expected_agent == "PythonAnalystAgent":
        state["analysis_records"] = SAMPLE_RECORDS

    result = agent_graph.invoke(state)

    # The final node is the Report Generator.
    assert result["current_agent"] == "ReportGeneratorAgent"

    assert result["workflow_status"] == expected_status

    # Specialist results remain separate from report results.
    assert len(result["agent_results"]) == 1
    assert result["agent_results"][0]["agent_name"] == expected_agent
    assert result["agent_results"][0]["status"] == "completed"

    # Independent verification.
    assert result["verification_result"]["agent_name"] == (
        "VerificationAgent"
    )

    assert result["verification_result"]["output"]["verified_agent"] == (
        expected_agent
    )

    assert result["verification_result"]["output"]["status"] == (
        "passed"
        if expected_status == "completed"
        else "needs_review"
    )

    # Executive report.
    assert result["report_result"]["agent_name"] == (
        "ReportGeneratorAgent"
    )
    assert result["report_result"]["status"] == expected_status

    report = result["report_result"]["output"]

    assert report["agent_name"] == "ReportGeneratorAgent"
    assert report["verification_status"] == (
        "passed"
        if expected_status == "completed"
        else "needs_review"
    )

    assert report["key_findings"]
    assert report["recommendations"]

    assert result["final_response"]
    assert "Verification:" in result["final_response"]
    assert "EXECUTIVE REPORT:" in result["final_response"]


def test_python_analyst_requires_dataset():
    result = agent_graph.invoke(
        {
            "user_task": "Calculate average customer churn",
            "agent_results": [],
            "errors": [],
        }
    )

    assert result["current_agent"] == "PythonAnalystAgent"
    assert result["workflow_status"] == "failed"
    assert result["agent_results"] == []
    assert "verification_result" not in result
    assert "report_result" not in result

    assert any(
        "requires analysis_records" in error
        for error in result["errors"]
    )


def test_python_analyst_returns_calculated_metrics():
    result = agent_graph.invoke(
        {
            "user_task": "Calculate average customer churn",
            "analysis_records": SAMPLE_RECORDS,
            "agent_results": [],
            "errors": [],
        }
    )

    output = result["agent_results"][0]["output"]

    assert result["workflow_status"] == "needs_review"
    assert output["key_metrics"]["mean__monthly_spend"] == 250.0
    assert output["key_metrics"]["mean__churned"] == 0.5

    verification = result["verification_result"]["output"]

    assert verification["status"] == "needs_review"
    assert "Python analysis reported limitations" in (
        verification["warnings"][0]
    )


def test_research_agent_requires_review_for_missing_information():
    result = agent_graph.invoke(
        {
            "user_task": "Research market trends",
            "agent_results": [],
            "errors": [],
        }
    )

    verification = result["verification_result"]["output"]

    assert result["workflow_status"] == "needs_review"
    assert verification["status"] == "needs_review"
    assert any(
        "unresolved missing information" in warning
        for warning in verification["warnings"]
    )

    assert result["report_result"]["status"] == "needs_review"


def test_sql_agent_passes_independent_verification():
    result = agent_graph.invoke(
        {
            "user_task": "Analyze quarterly revenue",
            "agent_results": [],
            "errors": [],
        }
    )

    verification = result["verification_result"]["output"]

    assert result["workflow_status"] == "completed"
    assert verification["status"] == "passed"
    assert verification["warnings"] == []

    assert result["report_result"]["status"] == "completed"


def test_verification_summary_is_in_final_response():
    result = agent_graph.invoke(
        {
            "user_task": "Analyze quarterly revenue",
            "agent_results": [],
            "errors": [],
        }
    )

    assert "Verification:" in result["final_response"]
    assert "verification passed" in (
        result["final_response"].lower()
    )


def test_rejected_verification_stops_report_generation():
    state = {
        "workflow_status": "failed",
        "verification_result": {
            "agent_name": "VerificationAgent",
            "status": "failed",
            "output": {
                "agent_name": "VerificationAgent",
                "status": "rejected",
                "verified_agent": "SQLAnalystAgent",
                "checks": [],
                "summary": "Unsafe SQL detected.",
                "warnings": [],
            },
            "error": None,
        },
    }

    assert route_after_verification(state) == "end"


@pytest.mark.parametrize(
    "verification_status",
    ["passed", "needs_review"],
)
def test_approved_verification_routes_to_report_generator(
    verification_status,
):
    agent_status = (
        "completed"
        if verification_status == "passed"
        else "needs_review"
    )

    state = {
        "workflow_status": agent_status,
        "verification_result": {
            "agent_name": "VerificationAgent",
            "status": agent_status,
            "output": {
                "agent_name": "VerificationAgent",
                "status": verification_status,
                "verified_agent": "SQLAnalystAgent",
                "checks": [],
                "summary": "Verification completed.",
                "warnings": [],
            },
            "error": None,
        },
    }

    assert route_after_verification(state) == "report_generator"


def test_missing_verification_stops_report_generation():
    assert route_after_verification(
        {"workflow_status": "failed"}
    ) == "end"


def test_supervisor_rejects_empty_task():
    result = supervisor_node({"user_task": ""})

    assert result["workflow_status"] == "failed"
    assert "User task cannot be empty." in result["errors"]


def test_agent_graph_routes_empty_task_to_end():
    result = agent_graph.invoke(
        {
            "user_task": "",
            "agent_results": [],
            "errors": [],
        }
    )

    assert result["workflow_status"] == "failed"
    assert "User task cannot be empty." in result["errors"]
    assert "final_response" not in result
    assert "verification_result" not in result
def test_sql_execution_completes_end_to_end_with_executed_results(
    monkeypatch,
):
    """Exercise the complete SQL workflow without a live database."""

    from src.orchestration import sql_execution

    class FakeRegistry:
        def __init__(self):
            self.calls = []

        def execute(self, agent_name, tool_name, **kwargs):
            self.calls.append(
                {
                    "agent_name": agent_name,
                    "tool_name": tool_name,
                    **kwargs,
                }
            )

            return {
                "success": True,
                "is_read_only": True,
                "query": kwargs["query"],
                "tables_used": ["customers"],
                "row_count": 2,
                "truncated": False,
                "rows": [
                    {
                        "id": 1,
                        "name": "Customer Alpha",
                        "city": "Mumbai",
                    },
                    {
                        "id": 2,
                        "name": "Customer Beta",
                        "city": "Pune",
                    },
                ],
            }

    fake_registry = FakeRegistry()

    monkeypatch.setattr(
        sql_execution,
        "build_tool_registry",
        lambda **kwargs: fake_registry,
    )

    result = agent_graph.invoke(
        {
            "user_task": "Analyze quarterly revenue",
            "agent_results": [],
            "errors": [],
            "enable_sql_execution": True,
        }
    )

    # The complete workflow must finish successfully.
    assert result["workflow_status"] == "completed"

    # Specialist analysis and independent verification must pass.
    assert result["agent_results"][0]["agent_name"] == "SQLAnalystAgent"
    assert result["verification_result"]["output"]["status"] == "passed"

    # The fake SQL registry must be called exactly once.
    assert len(fake_registry.calls) == 1
    assert fake_registry.calls[0]["agent_name"] == "SQLAnalystAgent"
    assert fake_registry.calls[0]["tool_name"] == "read_only_sql"
    assert fake_registry.calls[0]["query"] == "SELECT * FROM customers"

    # Actual SQL execution results must be stored in graph state.
    assert len(result["tool_results"]) == 1
    assert result["tool_results"][0]["success"] is True
    assert result["tool_results"][0]["row_count"] == 2

    # The report must include the executed database rows.
    report = result["report_result"]["output"]
    findings_text = " ".join(
        f"{finding['title']} {finding['detail']}"
        for finding in report["key_findings"]
    )

    assert "SQL execution results" in findings_text
    assert "Customer Alpha" in findings_text
    assert "Customer Beta" in findings_text
    assert "Mumbai" in findings_text
    assert "Pune" in findings_text

    # The final response must contain the executive report.
    assert "EXECUTIVE REPORT:" in result["final_response"]
    assert "Customer Alpha" in result["final_response"]
