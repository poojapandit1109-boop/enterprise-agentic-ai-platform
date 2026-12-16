"""Tests for FastAPI application and API routes."""

from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from api.main import app
from src.config import get_settings
from src.database.connection import get_db


@pytest.fixture
def client():
    """Create a test client with an overridden database dependency."""

    def override_get_db():
        yield object()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def make_task(**overrides):
    """Build a task response compatible with TaskResponse."""

    task = {
        "id": uuid4(),
        "title": "Analyze customer churn",
        "status": "pending",
        "input_data": {"source": "test"},
        "created_at": datetime.now(UTC),
    }
    task.update(overrides)
    return SimpleNamespace(**task)



def test_list_tasks_returns_paginated_response(client, monkeypatch):
    """Return tasks with pagination metadata."""

    task = make_task()
    captured = {}

    def list_mock(**kwargs):
        captured.update(kwargs)
        return [task], 42

    monkeypatch.setattr(
        "api.routes.tasks.list_tasks",
        list_mock,
    )

    response = client.get(
        "/api/v1/tasks?skip=5&limit=10"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data["items"]) == 1
    assert data["items"][0]["id"] == str(task.id)
    assert data["total"] == 42
    assert data["skip"] == 5
    assert data["limit"] == 10

    assert captured["skip"] == 5
    assert captured["limit"] == 10
    assert captured["status"] is None


def test_list_tasks_applies_status_filter(client, monkeypatch):
    """Pass the requested status filter to the repository."""

    task = make_task(status="completed")
    captured = {}

    def list_mock(**kwargs):
        captured.update(kwargs)
        return [task], 1

    monkeypatch.setattr(
        "api.routes.tasks.list_tasks",
        list_mock,
    )

    response = client.get(
        "/api/v1/tasks?status=completed"
    )

    assert response.status_code == 200
    assert response.json()["items"][0]["status"] == "completed"
    assert response.json()["total"] == 1
    assert captured["status"] == "completed"
    assert captured["skip"] == 0
    assert captured["limit"] == 20


@pytest.mark.parametrize(
    "query",
    [
        "?skip=-1",
        "?limit=0",
        "?limit=101",
        "?status=unknown",
    ],
)
def test_list_tasks_rejects_invalid_query_parameters(client, query):
    """Reject invalid pagination and status query parameters."""

    response = client.get(f"/api/v1/tasks{query}")

    assert response.status_code == 422


def test_root_endpoint_returns_application_information(client):
    response = client.get("/")

    assert response.status_code == 200

    data = response.json()

    assert data["application"] == get_settings().app_name
    assert data["environment"] == get_settings().app_env
    assert data["version"] == "0.1.0"
    assert data["status"] == "running"
    assert data["documentation"] == "/docs"


def test_liveness_endpoint_returns_ok(client):
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_endpoint_returns_ready_when_dependencies_are_available(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        "api.routes.health.check_database_connection",
        lambda: True,
    )
    monkeypatch.setattr(
        "api.routes.health.check_redis_connection",
        lambda: True,
    )

    response = client.get("/health/ready")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "ready"
    assert data["dependencies"] == {
        "postgresql": True,
        "redis": True,
    }


def test_readiness_endpoint_returns_503_when_dependency_is_unavailable(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        "api.routes.health.check_database_connection",
        lambda: False,
    )
    monkeypatch.setattr(
        "api.routes.health.check_redis_connection",
        lambda: True,
    )

    response = client.get("/health/ready")

    assert response.status_code == 503

    data = response.json()

    assert data["status"] == "not_ready"
    assert data["dependencies"] == {
        "postgresql": False,
        "redis": True,
    }


def test_create_task_returns_created_task(client, monkeypatch):
    task = make_task()

    create_mock = lambda **kwargs: task

    monkeypatch.setattr(
        "api.routes.tasks.create_task",
        create_mock,
    )

    response = client.post(
        "/api/v1/tasks",
        json={
            "title": "Analyze customer churn",
            "input_data": {"source": "test"},
        },
    )

    assert response.status_code == 201
    assert response.json()["title"] == "Analyze customer churn"
    assert response.json()["status"] == "pending"


def test_create_task_rejects_invalid_title(client):
    response = client.post(
        "/api/v1/tasks",
        json={
            "title": "AI",
            "input_data": {},
        },
    )

    assert response.status_code == 422


def test_get_task_returns_task(client, monkeypatch):
    task = make_task()

    monkeypatch.setattr(
        "api.routes.tasks.get_task",
        lambda db, task_id: task,
    )

    response = client.get(f"/api/v1/tasks/{task.id}")

    assert response.status_code == 200
    assert response.json()["id"] == str(task.id)
    assert response.json()["title"] == task.title


def test_get_task_returns_404_when_task_does_not_exist(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        "api.routes.tasks.get_task",
        lambda db, task_id: None,
    )

    response = client.get(f"/api/v1/tasks/{uuid4()}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Task not found"


def test_update_task_status_returns_updated_task(client, monkeypatch):
    task = make_task(status="completed")

    monkeypatch.setattr(
        "api.routes.tasks.update_task_status",
        lambda **kwargs: task,
    )

    response = client.patch(
        f"/api/v1/tasks/{task.id}/status",
        json={"status": "completed"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"


def test_update_task_status_returns_404_when_task_does_not_exist(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        "api.routes.tasks.update_task_status",
        lambda **kwargs: None,
    )

    response = client.patch(
        f"/api/v1/tasks/{uuid4()}/status",
        json={"status": "completed"},
    )

    assert response.status_code == 404


def test_update_task_status_rejects_invalid_status(client):
    response = client.patch(
        f"/api/v1/tasks/{uuid4()}/status",
        json={"status": "unknown"},
    )

    assert response.status_code == 422


def test_get_task_executions_returns_paginated_response(
    client,
    monkeypatch,
):
    """Return execution records with pagination metadata."""

    task = make_task()

    execution = SimpleNamespace(
        id=uuid4(),
        task_id=task.id,
        agent_name="ResearchAgent",
        status="completed",
        output="Research completed",
        metadata_json={},
        created_at=datetime.now(UTC),
    )

    captured = {}

    def execution_mock(**kwargs):
        captured.update(kwargs)
        return [execution], 42

    monkeypatch.setattr(
        "api.routes.tasks.get_task",
        lambda db, task_id: task,
    )
    monkeypatch.setattr(
        "api.routes.tasks.list_agent_executions",
        execution_mock,
    )

    response = client.get(
        f"/api/v1/tasks/{task.id}/executions?skip=5&limit=10"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data["items"]) == 1
    assert data["items"][0]["agent_name"] == "ResearchAgent"
    assert data["total"] == 42
    assert data["skip"] == 5
    assert data["limit"] == 10

    assert captured["task_id"] == task.id
    assert captured["skip"] == 5
    assert captured["limit"] == 10


@pytest.mark.parametrize(
    "query",
    [
        "?skip=-1",
        "?limit=0",
        "?limit=101",
    ],
)
def test_get_task_executions_rejects_invalid_pagination(
    client,
    query,
):
    """Reject invalid execution pagination parameters."""

    response = client.get(
        f"/api/v1/tasks/{uuid4()}/executions{query}"
    )

    assert response.status_code == 422


def test_get_task_executions_returns_404_for_missing_task(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        "api.routes.tasks.get_task",
        lambda db, task_id: None,
    )

    response = client.get(
        f"/api/v1/tasks/{uuid4()}/executions"
    )

    assert response.status_code == 404



def test_get_agent_execution_returns_execution(client, monkeypatch):
    """Return one execution belonging to the requested task."""

    task_id = uuid4()
    execution_id = uuid4()

    execution = SimpleNamespace(
        id=execution_id,
        task_id=task_id,
        agent_name="ResearchAgent",
        status="completed",
        output="Research completed successfully",
        metadata_json={"source": "test"},
        created_at=datetime.now(UTC),
    )

    captured = {}

    def execution_mock(**kwargs):
        captured.update(kwargs)
        return execution

    monkeypatch.setattr(
        "api.routes.tasks.get_agent_execution",
        execution_mock,
    )

    response = client.get(
        f"/api/v1/tasks/{task_id}/executions/{execution_id}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == str(execution_id)
    assert data["task_id"] == str(task_id)
    assert data["agent_name"] == "ResearchAgent"
    assert data["status"] == "completed"
    assert data["output"] == "Research completed successfully"
    assert data["metadata_json"] == {"source": "test"}

    assert captured["task_id"] == task_id
    assert captured["execution_id"] == execution_id


def test_get_agent_execution_returns_404_when_not_found(
    client,
    monkeypatch,
):
    """Return 404 when the execution does not belong to the task."""

    monkeypatch.setattr(
        "api.routes.tasks.get_agent_execution",
        lambda **kwargs: None,
    )

    response = client.get(
        f"/api/v1/tasks/{uuid4()}/executions/{uuid4()}"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Execution not found"


def test_delete_task_returns_204(client, monkeypatch):
    monkeypatch.setattr(
        "api.routes.tasks.delete_task",
        lambda db, task_id: True,
    )

    response = client.delete(
        f"/api/v1/tasks/{uuid4()}"
    )

    assert response.status_code == 204
    assert response.content == b""


def test_delete_task_returns_404_when_task_does_not_exist(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        "api.routes.tasks.delete_task",
        lambda db, task_id: False,
    )

    response = client.delete(
        f"/api/v1/tasks/{uuid4()}"
    )

    assert response.status_code == 404


def test_create_task_strips_surrounding_title_whitespace(client, monkeypatch):
    """Task titles should be trimmed before being saved."""

    captured = {}

    def create_mock(**kwargs):
        captured.update(kwargs)
        return make_task(title=kwargs["title"])

    monkeypatch.setattr(
        "api.routes.tasks.create_task",
        create_mock,
    )

    response = client.post(
        "/api/v1/tasks",
        json={
            "title": "  Analyze customer churn  ",
            "input_data": {},
        },
    )

    assert response.status_code == 201
    assert response.json()["title"] == "Analyze customer churn"
    assert captured["title"] == "Analyze customer churn"


def test_create_task_rejects_whitespace_only_title(client):
    """Whitespace-only titles should fail validation."""

    response = client.post(
        "/api/v1/tasks",
        json={
            "title": "     ",
            "input_data": {},
        },
    )

    assert response.status_code == 422


def test_create_task_rejects_unexpected_fields(client):
    """Task creation should reject unknown request fields."""

    response = client.post(
        "/api/v1/tasks",
        json={
            "title": "Analyze customer churn",
            "input_data": {},
            "unexpected_field": "not allowed",
        },
    )

    assert response.status_code == 422


def test_update_task_status_rejects_unexpected_fields(client):
    """Status updates should reject unknown request fields."""

    response = client.patch(
        f"/api/v1/tasks/{uuid4()}/status",
        json={
            "status": "completed",
            "unexpected_field": "not allowed",
        },
    )

    assert response.status_code == 422


def test_unexpected_exception_returns_safe_503_readiness_response(
    monkeypatch,
):
    """Unexpected dependency errors should produce a safe 503 response."""

    def raise_unexpected_error():
        raise RuntimeError("Sensitive internal database details")

    monkeypatch.setattr(
        "api.routes.health.check_database_connection",
        raise_unexpected_error,
    )
    monkeypatch.setattr(
        "api.routes.health.check_redis_connection",
        lambda: True,
    )

    with TestClient(
        app,
        raise_server_exceptions=False,
    ) as test_client:
        response = test_client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert response.json()["dependencies"] == {
        "postgresql": False,
        "redis": True,
    }
    assert "Sensitive internal database details" not in response.text

def test_get_task_execution_summary_returns_status_counts(
    client,
    monkeypatch,
):
    """Return aggregated execution counts for an existing task."""

    task = make_task()
    captured = {}

    def summary_mock(**kwargs):
        captured.update(kwargs)
        return {
            "completed": 3,
            "failed": 1,
            "running": 1,
        }

    monkeypatch.setattr(
        "api.routes.tasks.get_task",
        lambda db, task_id: task,
    )
    monkeypatch.setattr(
        "api.routes.tasks.get_agent_execution_summary",
        summary_mock,
    )

    response = client.get(
        f"/api/v1/tasks/{task.id}/executions/summary"
    )

    assert response.status_code == 200

    data = response.json()

    assert data == {
        "task_id": str(task.id),
        "total": 5,
        "completed": 3,
        "failed": 1,
        "running": 1,
        "pending": 0,
    }

    assert captured["task_id"] == task.id


def test_get_task_execution_summary_returns_zero_counts(
    client,
    monkeypatch,
):
    """Return zero counts when a task has no executions."""

    task = make_task()

    monkeypatch.setattr(
        "api.routes.tasks.get_task",
        lambda db, task_id: task,
    )
    monkeypatch.setattr(
        "api.routes.tasks.get_agent_execution_summary",
        lambda **kwargs: {},
    )

    response = client.get(
        f"/api/v1/tasks/{task.id}/executions/summary"
    )

    assert response.status_code == 200

    assert response.json() == {
        "task_id": str(task.id),
        "total": 0,
        "completed": 0,
        "failed": 0,
        "running": 0,
        "pending": 0,
    }


def test_get_task_execution_summary_returns_404_for_missing_task(
    client,
    monkeypatch,
):
    """Return 404 when the requested task does not exist."""

    monkeypatch.setattr(
        "api.routes.tasks.get_task",
        lambda db, task_id: None,
    )

    response = client.get(
        f"/api/v1/tasks/{uuid4()}/executions/summary"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Task not found"




def test_get_task_executions_applies_status_filter(
    client,
    monkeypatch,
):
    """Pass the requested execution status to the repository."""

    task = make_task()
    captured = {}

    execution = SimpleNamespace(
        id=uuid4(),
        task_id=task.id,
        agent_name="ResearchAgent",
        status="failed",
        output="Research failed",
        metadata_json={},
        created_at=datetime.now(UTC),
    )

    def execution_mock(**kwargs):
        captured.update(kwargs)
        return [execution], 1

    monkeypatch.setattr(
        "api.routes.tasks.get_task",
        lambda db, task_id: task,
    )
    monkeypatch.setattr(
        "api.routes.tasks.list_agent_executions",
        execution_mock,
    )

    response = client.get(
        f"/api/v1/tasks/{task.id}/executions?status=failed"
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["status"] == "failed"
    assert captured["task_id"] == task.id
    assert captured["status"] == "failed"
    assert captured["skip"] == 0
    assert captured["limit"] == 20


@pytest.mark.parametrize(
    "query",
    [
        "?status=unknown",
        "?status=cancelled",
    ],
)
def test_get_task_executions_rejects_invalid_status(
    client,
    query,
):
    """Reject unsupported execution status filters."""

    response = client.get(
        f"/api/v1/tasks/{uuid4()}/executions{query}"
    )

    assert response.status_code == 422


def test_readiness_returns_503_when_redis_is_unavailable(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        "api.routes.health.check_database_connection",
        lambda: True,
    )
    monkeypatch.setattr(
        "api.routes.health.check_redis_connection",
        lambda: False,
    )

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert response.json()["dependencies"] == {
        "postgresql": True,
        "redis": False,
    }


def test_readiness_returns_503_when_all_dependencies_are_unavailable(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        "api.routes.health.check_database_connection",
        lambda: False,
    )
    monkeypatch.setattr(
        "api.routes.health.check_redis_connection",
        lambda: False,
    )

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert response.json()["dependencies"] == {
        "postgresql": False,
        "redis": False,
    }


def test_readiness_handles_unexpected_redis_exception(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        "api.routes.health.check_database_connection",
        lambda: True,
    )

    def raise_unexpected_error():
        raise RuntimeError("Sensitive Redis connection details")

    monkeypatch.setattr(
        "api.routes.health.check_redis_connection",
        raise_unexpected_error,
    )

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert response.json()["dependencies"] == {
        "postgresql": True,
        "redis": False,
    }
    assert "Sensitive Redis connection details" not in response.text


def test_liveness_does_not_depend_on_infrastructure(
    client,
    monkeypatch,
):
    def unexpected_dependency_call():
        raise AssertionError("Liveness must not check dependencies.")

    monkeypatch.setattr(
        "api.routes.health.check_database_connection",
        unexpected_dependency_call,
    )
    monkeypatch.setattr(
        "api.routes.health.check_redis_connection",
        unexpected_dependency_call,
    )

    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
